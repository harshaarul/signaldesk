#!/usr/bin/env python3
"""Acquire a bounded, reproducible prefix of official Amazon 2018 electronics data.

The source archives are large. HTTP Range chunks are cached and decompressed from
the beginning; only enough compressed bytes to obtain the requested rows are read.
Cached .gz.part files are prefixes, NOT complete or independently valid archives.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import gzip
import hashlib
import html
import json
from pathlib import Path
import re
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
BASE = 'https://mcauleylab.ucsd.edu/public_datasets/data/amazon_v2/'
REVIEW_URL = BASE + 'categoryFilesSmall/Electronics_5.json.gz'
META_URL = BASE + 'metaFiles2/meta_Electronics.json.gz'
CHUNK = 4 * 1024 * 1024
EMAIL = re.compile(r'\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b', re.I)
PHONE = re.compile(r'(?<!\w)(?:\+\d{1,3}[ -]?)?(?:\d[ -]?){10,13}(?!\w)')


def emit(value):
    print(json.dumps(value, ensure_ascii=False), flush=True)


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def dump(path, value):
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
    tmp.replace(path)


class CachedRangeReader:
    """Minimal seek-free reader that persists exact contiguous HTTP byte ranges."""
    def __init__(self, url, path, max_bytes):
        self.url, self.path, self.max_bytes = url, path, max_bytes
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.file = path.open('r+b' if path.exists() else 'w+b')
        self.position = 0
        self.info_path = path.with_suffix(path.suffix + '.json')
        self.info = json.loads(self.info_path.read_text()) if self.info_path.exists() else {'url': url}
        if self.info.get('url') != url:
            raise ValueError('Cache URL differs from requested source')

    def read(self, size=-1):
        if size < 0:
            raise ValueError('Unbounded reads are disabled')
        while self.path.stat().st_size < self.position + size:
            start = self.path.stat().st_size
            total = self.info.get('source_content_length')
            if total is not None and start >= total:
                break
            if start >= self.max_bytes:
                raise RuntimeError('Configured download bound reached: ' + str(self.path))
            end = min(start + CHUNK, self.max_bytes) - 1
            if total is not None:
                end = min(end, total - 1)
            request = urllib.request.Request(self.url, headers={
                'User-Agent': 'CSI4901-academic-research/1.0',
                'Range': f'bytes={start}-{end}', 'Accept-Encoding': 'identity'})
            for attempt in range(4):
                try:
                    with urllib.request.urlopen(request, timeout=90) as response:
                        content_range = response.headers.get('Content-Range', '')
                        if response.status != 206 or not content_range.startswith(f'bytes {start}-'):
                            raise RuntimeError('Server did not honor bounded Range request')
                        etag = response.headers.get('ETag')
                        if self.info.get('etag') and etag != self.info['etag']:
                            raise RuntimeError('Source ETag changed; remove this cache before retrying')
                        body = response.read(end - start + 2)
                        expected = int(content_range.split(' ')[1].split('/')[0].split('-')[1]) - start + 1
                        if len(body) != expected:
                            raise RuntimeError('Incomplete HTTP range')
                        self.file.seek(start)
                        self.file.write(body)
                        self.file.flush()
                        self.info.update({'etag': etag, 'last_modified': response.headers.get('Last-Modified'),
                                          'source_content_length': int(content_range.split('/')[-1]),
                                          'cached_bytes': start + len(body),
                                          'last_downloaded_at_utc': datetime.now(timezone.utc).isoformat()})
                        dump(self.info_path, self.info)
                        emit({'stage': 'download', 'source': self.path.name,
                              'cached_mib': round((start + len(body)) / 1024 / 1024, 2)})
                        break
                except Exception:
                    if attempt == 3:
                        raise
                    time.sleep(1 + attempt)
        self.file.seek(self.position)
        data = self.file.read(size)
        self.position += len(data)
        return data

    def close(self):
        self.file.close()


def cleaned(text):
    redacted = PHONE.sub('[phone redacted]', EMAIL.sub('[email redacted]', text))
    return redacted, re.sub(r'\W+', ' ', redacted.casefold()).strip()


def acquire(args):
    started = time.perf_counter()
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    cache_at_start = {name: (out / name).stat().st_size if (out / name).exists() else 0
                      for name in ('reviews_source.gz.part', 'metadata_source.gz.part')}
    accepted_path = out / 'raw_reviews.jsonl'
    index_path = out / 'review_index.jsonl'
    excluded = Counter()
    products, users, keys, ids, global_texts = Counter(), set(), set(), set(), set()
    ratings = Counter()
    redacted_count, first_date, last_date, seen = 0, None, None, 0
    reader = CachedRangeReader(REVIEW_URL, out / 'reviews_source.gz.part', args.max_download_mib * 1024**2)
    try:
        with gzip.GzipFile(fileobj=reader) as archive, accepted_path.open('wb') as accepted, index_path.open('w') as index:
            while len(ids) < args.target:
                raw_line = archive.readline()
                if not raw_line:
                    raise RuntimeError('Source exhausted before target')
                seen += 1
                try:
                    row = json.loads(raw_line)
                except (ValueError, TypeError):
                    excluded['invalid_json'] += 1
                    continue
                text = row.get('reviewText')
                asin = row.get('asin')
                if not isinstance(text, str) or not text.strip():
                    excluded['empty_or_non_string_reviewText'] += 1
                    continue
                if not isinstance(asin, str) or not re.fullmatch('[A-Z0-9]{10}', asin):
                    excluded['missing_or_invalid_asin'] += 1
                    continue
                if len(text.strip()) > 20000:
                    excluded['review_over_20000_characters'] += 1
                    continue
                try:
                    rating = float(row['overall'])
                    if rating not in (1, 2, 3, 4, 5):
                        raise ValueError()
                    timestamp = datetime.fromtimestamp(int(row['unixReviewTime']), timezone.utc)
                except (KeyError, ValueError, TypeError, OverflowError):
                    excluded['invalid_rating_or_source_timestamp'] += 1
                    continue
                visible_text, canonical = cleaned(text.strip())
                if not canonical:
                    excluded['empty_after_normalization'] += 1
                    continue
                key = (asin, canonical)
                if key in keys:
                    excluded['duplicate_product_and_normalized_redacted_text'] += 1
                    continue
                if canonical in global_texts:
                    excluded['duplicate_normalized_redacted_text_across_asins'] += 1
                    continue
                record_id = 'amz18-' + hashlib.sha256(raw_line.rstrip(b'\r\n')).hexdigest()[:32]
                if record_id in ids:
                    excluded['duplicate_source_record_id'] += 1
                    continue
                keys.add(key)
                global_texts.add(canonical)
                ids.add(record_id)
                products[asin] += 1
                if row.get('reviewerID'):
                    users.add(str(row['reviewerID']))
                ratings[str(int(rating))] += 1
                redacted_count += visible_text != text.strip()
                first_date = min(timestamp, first_date) if first_date else timestamp
                last_date = max(timestamp, last_date) if last_date else timestamp
                accepted.write(raw_line.rstrip(b'\r\n') + b'\n')
                index.write(json.dumps({'id': record_id, 'source_line': seen,
                    'source_record_sha256': hashlib.sha256(raw_line.rstrip(b'\r\n')).hexdigest()}) + '\n')
                count = len(ids)
                if count % 10000 == 0:
                    emit({'stage': 'reviews_retained', 'count': count, 'source_rows_seen': seen,
                          'distinct_products': len(products), 'elapsed_seconds': round(time.perf_counter()-started, 2)})
        review_http = dict(reader.info)
    finally:
        reader.close()

    metadata, metadata_seen, metadata_unparseable = {}, 0, 0
    metadata_stop = 'all_selected_asins_matched'
    reader = CachedRangeReader(META_URL, out / 'metadata_source.gz.part', args.max_download_mib * 1024**2)
    try:
        with gzip.GzipFile(fileobj=reader) as archive, (out / 'raw_metadata.jsonl').open('wb') as raw_meta:
            while len(metadata) < len(products):
                if metadata_seen >= args.max_metadata_rows:
                    metadata_stop = 'configured_metadata_row_limit'
                    break
                raw_line = archive.readline()
                if not raw_line:
                    metadata_stop = 'source_exhausted'
                    break
                metadata_seen += 1
                try:
                    row = json.loads(raw_line)
                except (ValueError, TypeError):
                    metadata_unparseable += 1
                    continue
                asin = row.get('asin')
                if asin in products and asin not in metadata:
                    title = html.unescape(str(row.get('title') or '')).strip()
                    brand = html.unescape(str(row.get('brand') or '')).strip()
                    # Source fields are recorded as supplied; marketplace-style brand values
                    # are not silently recast as verified manufacturers.
                    metadata[asin] = {'asin': asin, 'title': title, 'brand': brand,
                        'category': row.get('category', []), 'source_line': metadata_seen,
                        'source_record_sha256': hashlib.sha256(raw_line.rstrip(b'\r\n')).hexdigest()}
                    raw_meta.write(raw_line.rstrip(b'\r\n') + b'\n')
                if metadata_seen % 20000 == 0:
                    emit({'stage': 'metadata_join', 'source_rows_seen': metadata_seen,
                          'products_matched': len(metadata), 'products_required': len(products)})
        meta_http = dict(reader.info)
    finally:
        reader.close()

    normalized_path = out / 'normalized_reviews.jsonl'
    temp_path = normalized_path.with_suffix('.jsonl.tmp')
    with accepted_path.open() as raw, index_path.open() as index, temp_path.open('w') as normalized:
        for raw_line, index_line in zip(raw, index):
            row, ref = json.loads(raw_line), json.loads(index_line)
            asin = row['asin']
            meta = metadata.get(asin, {})
            text, _ = cleaned(row['reviewText'].strip())
            customer_id = ('amazon-user-' + hashlib.sha256(str(row['reviewerID']).encode()).hexdigest()[:24]
                           if row.get('reviewerID') else '')
            result = {'id': ref['id'], 'text': text, 'product_id': asin,
                'product_name': meta.get('title') or asin,
                'brand': meta.get('brand') or 'Not available in source',
                'source': 'Amazon Reviews 2018 / Electronics 5-core',
                'created_at': datetime.fromtimestamp(int(row['unixReviewTime']), timezone.utc).isoformat(),
                'customer_id': customer_id, 'rating': float(row['overall']),
                'provenance': {'dataset': 'Amazon Reviews 2018', 'subset': 'Electronics_5',
                    'source_url': REVIEW_URL, 'source_line': ref['source_line'],
                    'source_record_sha256': ref['source_record_sha256'],
                    'metadata_source_line': meta.get('source_line')}}
            normalized.write(json.dumps(result, ensure_ascii=False) + '\n')
    temp_path.replace(normalized_path)
    with (out / 'products.jsonl').open('w') as handle:
        for asin, count in products.items():
            handle.write(json.dumps({'product_id': asin, 'review_count': count,
                'metadata_available': asin in metadata, **metadata.get(asin, {})}, ensure_ascii=False) + '\n')

    retained = len(ids)
    title_reviews = sum(products[a] for a, m in metadata.items() if m['title'])
    brand_reviews = sum(products[a] for a, m in metadata.items() if m['brand'])
    file_names = ['normalized_reviews.jsonl', 'raw_reviews.jsonl', 'review_index.jsonl',
                  'products.jsonl', 'raw_metadata.jsonl', 'reviews_source.gz.part', 'metadata_source.gz.part']
    provenance = {
        'status': 'complete', 'dataset': 'Amazon Reviews 2018', 'category': 'Electronics',
        'subset': '5-core', 'requested_rows': args.target, 'retained_rows': retained,
        'real_public_reviews': True, 'synthetic_reviews': 0,
        'acquired_at_utc': datetime.now(timezone.utc).isoformat(),
        'source_page': BASE + 'index.html', 'original_source_page': 'https://cseweb.ucsd.edu/~jmcauley/datasets/amazon_v2/index.html',
        'citation': {'authors': ['Jianmo Ni', 'Jiacheng Li', 'Julian McAuley'], 'year': 2019,
            'title': 'Justifying Recommendations using Distantly-Labeled Reviews and Fine-Grained Aspects',
            'venue': 'EMNLP-IJCNLP', 'url': 'https://aclanthology.org/D19-1018/', 'doi': '10.18653/v1/D19-1018'},
        'reviews_source': review_http, 'metadata_source': meta_http,
        'source_rows_seen': seen, 'exclusions': dict(excluded),
        'deduplication': 'Global text uniqueness: email/phone-redacted text casefolded, non-word runs collapsed to one space, stripped. Keep the first source occurrence of each resulting text across all ASINs. No fuzzy matching. This also removes independently written identical short reviews.',
        'globally_unique_normalized_texts': len(global_texts),
        'rows_with_email_or_phone_redaction': redacted_count,
        'distinct_products': len(products), 'distinct_source_reviewers': len(users),
        'rating_counts': dict(sorted(ratings.items())),
        'earliest_review_at_utc': first_date.isoformat(), 'latest_review_at_utc': last_date.isoformat(),
        'product_review_density': {'minimum': min(products.values()), 'maximum': max(products.values()),
            'mean': retained / len(products), 'products_with_at_least_5_retained_reviews': sum(v >= 5 for v in products.values()),
            'products_with_at_least_20_retained_reviews': sum(v >= 20 for v in products.values())},
        'metadata': {'source_rows_seen': metadata_seen, 'invalid_json_rows': metadata_unparseable,
            'stop_reason': metadata_stop, 'matched_products': len(metadata),
            'missing_products': sorted(set(products) - set(metadata)),
            'products_with_source_title': sum(bool(m['title']) for m in metadata.values()),
            'products_with_source_brand': sum(bool(m['brand']) for m in metadata.values()),
            'reviews_with_source_title': title_reviews, 'reviews_with_source_brand': brand_reviews,
            'review_title_coverage': title_reviews / retained, 'review_brand_coverage': brand_reviews / retained},
        'transformations': ['Review text is original reviewText, stripped and email/phone patterns redacted.',
            'Product titles and brand fields are HTML-unescaped publisher metadata; absent title falls back to ASIN and absent brand is explicitly unavailable.',
            'Reviewer identifiers are deterministically SHA-256 pseudonymized; reviewerName is omitted from normalized records.',
            'Dates are converted from the original unixReviewTime into UTC ISO timestamps.',
            'No sales totals, revenue impact, complaint priorities, manufacturer identity, or other unsupported labels are fabricated.'],
        'selection': 'Deterministic earliest eligible source-file rows, stopping at target. Product-ordered convenience prefix; not random and not population-representative.',
        'limitations': ['Historical reviews, not live enterprise data or current defect incidence.',
            'Electronics taxonomy includes accessories and some non-electronic/catalog anomalies; not a laptop-only sample.',
            '5-core density applies to the full publisher corpus; this filtered prefix does not inherit that guarantee.',
            'Review star ratings are observed overall ratings, not gold aspect sentiment or business-priority labels.',
            'Publisher brand fields are noisy catalog strings, not verified manufacturer identities.',
            'Global text deduplication removes both copied variant reviews and independently written identical short reviews, changes product density, and is order-dependent.',
            'The final product may be truncated when the target row count is reached.',
            'Raw local research files preserve public source content and may contain identifiers; normalized application records omit reviewer names and redact email/phone patterns.'],
        'rights': {'explicit_dataset_license_found': False,
            'note': 'The publisher makes this research dataset accessible and requests citation. No blanket permissive license for the underlying Amazon reviews or product metadata was verified. Public access and paper licensing do not imply unrestricted redistribution or commercial reuse. Keep this as local academic research data and review applicable source rights before redistribution.'},
        'files': {name: {'bytes': (out / name).stat().st_size, 'sha256': sha256(out / name)} for name in file_names},
        'cache_note': 'The .gz.part files are exact contiguous byte prefixes downloaded with HTTP Range, not complete gzip files. The source total lengths refer to full remote files, not downloaded bytes.',
        'cached_source_bytes_at_run_start': cache_at_start,
        'acquisition_seconds': round(time.perf_counter() - started, 3)}
    assert seen == retained + sum(excluded.values())
    assert retained >= args.target
    dump(out / 'provenance.json', provenance)
    emit({'stage': 'complete', 'retained_rows': retained, 'distinct_products': len(products),
          'title_coverage': title_reviews / retained, 'brand_coverage': brand_reviews / retained,
          'path': str(normalized_path), 'seconds': provenance['acquisition_seconds']})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', type=int, default=100500)
    parser.add_argument('--output', type=Path, default=ROOT / 'data/public/amazon_100k')
    parser.add_argument('--max-download-mib', type=int, default=256,
                        help='Maximum compressed bytes to cache per source archive.')
    parser.add_argument('--max-metadata-rows', type=int, default=200000)
    args = parser.parse_args()
    if args.target < 1:
        parser.error('--target must be positive')
    acquire(args)


if __name__ == '__main__':
    main()
