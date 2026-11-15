#!/usr/bin/env python3
"""Read-only HTTP verification of the real-review application after final loading.

Checks every issue page, every source CSV row, record search, filter behavior,
bounded dashboard payload, and complete evidence paging for selected issues.
It makes GET requests only and never changes workflow or the application DB.
"""
import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import time
from urllib.parse import urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default='http://127.0.0.1:8765')
    parser.add_argument('--dataset', default='amazon-100k')
    parser.add_argument('--minimum-reviews', type=int, default=100000)
    parser.add_argument('--evidence-issues', type=int, default=20)
    parser.add_argument('--source', type=Path, default=ROOT / 'data/public/amazon_100k/normalized_reviews.jsonl')
    parser.add_argument('--output', type=Path, default=ROOT / 'artifacts/real_application_verification.json')
    args = parser.parse_args()
    started = time.perf_counter()
    measurements, checks = [], Counter()

    def check(condition, message):
        if not condition:
            raise AssertionError(message)
        checks[message] += 1

    def url(path, **query):
        return args.url.rstrip('/') + path + '?' + urlencode({'dataset': args.dataset, **query})

    def get(path, **query):
        before = time.perf_counter()
        with urlopen(url(path, **query), timeout=120) as response:
            body = response.read()
            result = json.loads(body)
        measurements.append({'endpoint': path, 'seconds': round(time.perf_counter()-before, 4), 'bytes': len(body)})
        return result

    health = get('/api/health')
    check(health['status'] == 'ok', 'Health endpoint reports ok')
    dashboard = get('/api/dashboard')
    dataset, summary = dashboard['dataset'], dashboard['summary']
    count = dataset['row_count']
    check(count >= args.minimum_reviews, 'Persisted source reviews meet the requested minimum')
    check(dataset['version'] == dataset['analyzed_version'] and not dataset['error'], 'Analysis matches the current dataset version without errors')
    check(summary['input_records'] == count == summary['unique_records'], 'All persisted source rows were analyzed without deduplication loss')
    check(dataset['metadata'].get('globally_unique_normalized_texts') == count,
          'Loaded provenance records global normalized-text uniqueness for every source row')
    check(len(dashboard['issues']) <= 20, 'Dashboard contains at most twenty issues')
    check(all(len(i.get('evidence', [])) <= 8 for i in dashboard['issues']), 'Dashboard contains at most eight evidence snippets per issue')
    total = dashboard['issues_total']
    check(total == summary['issue_count'] == dashboard['overview']['issue_count'], 'Dashboard and engine issue totals agree')
    check(sum(dashboard['overview']['tier_counts'].values()) == total, 'Priority tier counts cover every issue')
    check(sum(dashboard['overview']['workflow_counts'].values()) == total, 'Workflow counts cover every issue')
    check(sum(x['count'] for x in dashboard['overview']['monthly_reviews']) == count,
          'Monthly historical review counts cover the corpus')

    # Traverse the complete issue index rather than accepting the dashboard sample.
    all_issues, issue_ids, ranks = [], set(), []
    for offset in range(0, total, 100):
        page = get('/api/issues', offset=offset, limit=100)
        check(page['total'] == total, 'Issue pages preserve the dataset total')
        check(len(page['items']) == min(100, total-offset), 'Issue pages have the expected row count')
        for item in page['items']:
            check(item['id'] not in issue_ids, 'Issue pagination does not repeat IDs')
            issue_ids.add(item['id'])
            ranks.append(item['rank'])
            all_issues.append({k:item[k] for k in ('id','rank','evidence_count','brand','complaint_count')})
    check(len(all_issues) == total, 'Every issue is reachable through pagination')
    check(ranks == list(range(1, total+1)), 'Default issue pagination follows contiguous priority ranks')
    check(not get('/api/issues', offset=total, limit=100)['items'], 'Issue page after the last result is empty')

    # Hash and parse the SAME source stream, then compare every live exported
    # record with that acquired input rather than relying on advertised counts.
    source_digest = hashlib.sha256()
    expected_fingerprints = {}
    with args.source.open('rb') as source:
        for line in source:
            source_digest.update(line)
            if not line.strip():
                continue
            row = json.loads(line)
            canonical = re.sub(r'\W+', ' ', row['text'].casefold()).strip()
            expected_fingerprints[row['id']] = hashlib.sha256(canonical.encode('utf-8')).digest()
    expected_source_hash = dataset['metadata']['files'][args.source.name]['sha256']
    check(source_digest.hexdigest() == expected_source_hash, 'Same-read source checksum matches loaded provenance')
    check(len(expected_fingerprints) == count, 'Acquired input ID count matches the persisted dataset')

    # A streamed CSV traverses all records without a thousand OFFSET queries.
    source_ids, source_texts = set(), set()
    source_brands = Counter()
    export_started = time.perf_counter()
    with urlopen(url('/api/export', format='reviews'), timeout=120) as response:
        advertised_bytes = int(response.headers.get('Content-Length', '0'))
        rows = csv.DictReader(io.TextIOWrapper(response, encoding='utf-8', newline=''))
        for row in rows:
            check(row['id'] not in source_ids, 'Source export does not repeat record IDs')
            check(bool(row['text'].strip()), 'Source export contains nonempty review text')
            source_ids.add(row['id'])
            source_brands[row['brand']] += 1
            canonical = re.sub(r'\W+', ' ', row['text'].casefold()).strip()
            check(canonical not in source_texts, 'Actual source export contains globally distinct normalized review texts')
            source_texts.add(canonical)
            check(hashlib.sha256(canonical.encode('utf-8')).digest() == expected_fingerprints.get(row['id']),
                  'Every exported review ID and normalized text matches the same-read acquired source')
    export_seconds = time.perf_counter() - export_started
    check(len(source_ids) == count, 'Source CSV export contains every persisted review exactly once')
    check(len(source_texts) == count, 'Actual exported corpus has the claimed number of globally unique texts')
    for offset in sorted({0, count//2, max(0, count-100), count}):
        page = get('/api/records', offset=offset, limit=100)
        check(page['total'] == count, 'Review pages preserve the dataset total')
        check(len(page['records']) == min(100, max(0, count-offset)), 'Review pages have the expected row count')
        check(all(r['id'] in source_ids for r in page['records']), 'Paged reviews are present in complete source export')
    query = 'battery'
    search = get('/api/records', q=query, limit=100)
    check(search['total'] > 0, 'Real review search returns battery mentions')
    check(all(query in row['text'].casefold() for row in search['records']), 'Every returned review matches the requested search text')

    # Cover top priority, largest evidence sets, and the end of the ranking.
    selected = {}
    candidates = (all_issues[:args.evidence_issues//2] +
                  sorted(all_issues, key=lambda x: x.get('evidence_count', 0), reverse=True)[:args.evidence_issues//2] +
                  all_issues[-2:])
    evidence_checks, evidence_records_checked = [], 0
    for issue in candidates:
        selected[issue['id']] = issue
    for issue in selected.values():
        expected = issue['evidence_count']
        collected = set()
        for offset in range(0, expected, 100):
            page = get('/api/evidence', issue=issue['id'], offset=offset, limit=100)
            check(page['total'] == expected, 'Evidence API total matches persisted issue count')
            check(len(page['records']) == min(100, expected-offset), 'Evidence page has expected length')
            for record in page['records']:
                rid = record['record_id']
                check(rid in source_ids, 'Evidence points to a real persisted source record')
                check(rid not in collected, 'Evidence pages do not repeat a source record within an issue')
                collected.add(rid)
        check(len(collected) == expected, 'Complete evidence pagination reaches every claimed record')
        check(not get('/api/evidence', issue=issue['id'], offset=expected, limit=100)['records'],
              'Evidence page after the last record is empty')
        evidence_records_checked += len(collected)
        evidence_checks.append({'issue_id': issue['id'], 'evidence_records': expected})

    first = all_issues[0]
    detail = get('/api/issue', id=first['id'])
    check(detail['id'] == first['id'] and detail['evidence_count'] == first['evidence_count'], 'Issue detail matches the issue index')
    brand_page = get('/api/issues', brand=first['brand'], limit=100)
    check(all(x['brand'] == first['brand'] for x in brand_page['items']), 'Brand filter returns only the requested source brand')
    # Use the smallest actual issue-bearing brand so this scope regression does
    # not require constructing another whole-corpus evidence bundle.
    issue_brands = Counter(i['brand'] for i in all_issues)
    scoped_brand = min(issue_brands, key=lambda b: (issue_brands[b], b))
    scoped_json = get('/api/export', format='json', brand=scoped_brand)
    check(len(scoped_json['issues']) == issue_brands[scoped_brand], 'Scoped evidence export includes all issues of the selected brand')
    check(all(i['brand'] == scoped_brand for i in scoped_json['issues']), 'Scoped evidence export excludes other brands')
    check(all(len(i['evidence']) == i['evidence_count'] for i in scoped_json['issues']), 'Scoped JSON export includes complete evidence rather than dashboard samples')
    scoped_rows = 0
    expected_csv_brand = scoped_brand
    risky = scoped_brand.lstrip(' \t\r\n')[:1]
    if scoped_brand and (scoped_brand[0] in '\t\r\n' or (risky and risky in '=+-@')):
        expected_csv_brand = "'" + scoped_brand
    with urlopen(url('/api/export', format='reviews', brand=scoped_brand), timeout=120) as response:
        for row in csv.DictReader(io.TextIOWrapper(response, encoding='utf-8', newline='')):
            check(row['brand'] == expected_csv_brand, 'Scoped source CSV export excludes all other brands')
            check(row['id'] in source_ids, 'Scoped source CSV contains existing review IDs')
            scoped_rows += 1
    check(scoped_rows == source_brands[expected_csv_brand], 'Scoped source CSV contains every review of the selected brand')
    frequency_page = get('/api/issues', sort='frequency', limit=100)
    frequencies = [x['complaint_count'] for x in frequency_page['items']]
    check(frequencies == sorted(frequencies, reverse=True), 'Frequency sort orders complaint counts descending')
    end_dashboard = get('/api/dashboard')
    check(end_dashboard['dataset']['version'] == dataset['version'], 'Read-only verification leaves the dataset version unchanged')

    proof = {'status': 'passed', 'base_url': args.url, 'dataset_id': args.dataset,
        'source_review_rows_verified': count, 'globally_unique_normalized_texts': len(source_texts),
        'issue_rows_verified': total, 'issue_pages_checked': (total + 99)//100,
        'source_csv_export_bytes': advertised_bytes, 'source_csv_export_seconds': round(export_seconds, 4),
        'evidence_issues_checked': len(selected), 'evidence_records_checked': evidence_records_checked,
        'evidence_checks': evidence_checks, 'review_search': {'query': query, 'matching_rows': search['total']},
        'assertions_passed': sum(checks.values()), 'assertion_counts': dict(sorted(checks.items())),
        'same_read_source_sha256': source_digest.hexdigest(),
        'brand_export_check': {'brand': scoped_brand, 'source_reviews': scoped_rows, 'issues': issue_brands[scoped_brand]},
        'http_get_requests': len(measurements)+2, 'elapsed_seconds': round(time.perf_counter()-started, 4),
        'dashboard_bytes': measurements[1]['bytes'], 'http_measurements': measurements,
        'scope': 'Actual local application HTTP responses. Every issue page and source CSV row; full evidence paging for selected issues. GET only; not a concurrent load test or a claim of model accuracy.'}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(proof, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps({k:v for k,v in proof.items() if k not in ('http_measurements','assertion_counts','evidence_checks')}, indent=2))


if __name__ == '__main__':
    main()
