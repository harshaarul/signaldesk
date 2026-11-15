#!/usr/bin/env python3
"""Measure a real import -> SQLite -> analysis -> dashboard HTTP run in isolation.

This uses synthetic, uniquely worded case records and one laptop product with
seven aspect groups. It is a single-run operational smoke benchmark, not a
concurrent-user load test or evidence of model quality.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import http.client
import json
import os
from pathlib import Path
import platform
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rows', type=int, default=50000)
    parser.add_argument('--output', type=Path, default=ROOT / 'artifacts/api_scale_check.json')
    args = parser.parse_args()
    if not 1 <= args.rows <= 50000:
        parser.error('--rows must be between 1 and 50000')
    templates = [
        'The battery drains after two hours of normal use',
        'The charger stopped working during ordinary use',
        'The fan is noisy under a normal workload',
        'The screen flickers during ordinary use',
        'The keyboard is unresponsive during typing',
        'The wi-fi disconnects during routine use',
        'The package arrived late for the scheduled handover',
    ]
    generated = time.perf_counter()
    dates = [(datetime(2026, 9, 1) + timedelta(days=n)).date().isoformat() for n in range(45)]
    rows = [
        {'id': f'CASE-{i:06d}', 'text': templates[i % 7] + f'. Case reference SD-{i:06d}.',
         'product_id': 'SCALE-LAPTOP', 'product_name': 'Scale fixture laptop',
         'brand': 'Scale fixture (synthetic)', 'source': 'support_ticket',
         'created_at': dates[i % 45], 'customer_id': f'C{i:07d}'}
        for i in range(args.rows)
    ]
    body = json.dumps({'name': 'Synthetic API scale check', 'records': rows}, separators=(',', ':')).encode()
    generation_seconds = time.perf_counter() - generated
    del rows
    if len(body) > 25 * 1024 * 1024:
        raise RuntimeError('Benchmark fixture unexpectedly exceeds server import byte limit')

    with tempfile.TemporaryDirectory(prefix='signaldesk-api-scale-') as directory:
        temp = Path(directory)
        database = temp / 'isolated.sqlite3'
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        env = dict(os.environ, SIGNALDESK_DB=str(database))
        log = open(temp / 'server.log', 'w+')
        process = subprocess.Popen([sys.executable, '-m', 'app.server', '--no-seed', '--port', str(port)],
                                   cwd=ROOT, env=env, stdout=log, stderr=log)

        def request(method, path, payload=None):
            started = time.perf_counter()
            connection = http.client.HTTPConnection('127.0.0.1', port, timeout=60)
            try:
                headers = {'Content-Type': 'application/json'} if payload is not None else {}
                connection.request(method, path, body=payload, headers=headers)
                response = connection.getresponse()
                raw = response.read()
                return response.status, raw, time.perf_counter() - started
            finally:
                connection.close()

        def get_json(path):
            code, raw, elapsed = request('GET', path)
            if code != 200:
                raise RuntimeError(f'GET {path}: {code}: {raw[:500]!r}')
            return json.loads(raw), len(raw), elapsed

        try:
            ready_deadline = time.monotonic() + 10
            while time.monotonic() < ready_deadline:
                if process.poll() is not None:
                    raise RuntimeError('Isolated server exited on startup')
                try:
                    health, _, _ = get_json('/api/health')
                    break
                except (OSError, ConnectionError):
                    time.sleep(.03)
            else:
                raise RuntimeError('Isolated server did not start')
            pipeline_start = time.perf_counter()
            status, imported_raw, import_seconds = request('POST', '/api/import', body)
            if status != 201:
                raise RuntimeError(f'Import failed: {status}: {imported_raw[:500]!r}')
            imported = json.loads(imported_raw)
            did, jid = imported['dataset_id'], imported['job_id']
            print(f'Imported {args.rows:,} records in {import_seconds:.3f}s; waiting for analysis.', flush=True)
            polls = 0
            deadline = time.monotonic() + 180
            while time.monotonic() < deadline:
                job, _, _ = get_json('/api/jobs/' + jid)
                polls += 1
                if job['status'] == 'complete':
                    break
                if job['status'] == 'failed':
                    raise RuntimeError(f'Analysis failed: {job}')
                time.sleep(.1)
            else:
                raise RuntimeError('Analysis did not complete within three minutes')
            until_analysis_complete = time.perf_counter() - pipeline_start
            dashboard, dashboard_bytes, dashboard_seconds = get_json('/api/dashboard?' + urlencode({'dataset': did}))
            end_to_end_seconds = time.perf_counter() - pipeline_start
            summary = dashboard['summary']
            issues = dashboard['issues']
            if summary['unique_records'] != args.rows or summary['duplicates_removed'] != 0:
                raise AssertionError(f'Unexpected record aggregation: {summary}')
            if len(issues) != min(7, args.rows):
                raise AssertionError(f'Expected seven issue groups; got {len(issues)}')
            sampled = sum(len(i['evidence']) for i in issues)
            if any(len(i['evidence']) > 8 for i in issues) or sum(i['evidence_count'] for i in issues) != args.rows:
                raise AssertionError('Dashboard evidence samples or total counts are incorrect')
            if 'records' in dashboard:
                raise AssertionError('Dashboard exposes the full input record list')
            records_page, records_page_bytes, records_page_seconds = get_json('/api/records?' + urlencode({'dataset': did, 'limit': 100, 'offset': max(0, args.rows - 100)}))
            if records_page['total'] != args.rows:
                raise AssertionError('Record pagination total mismatch')
            selected = max(issues, key=lambda i: i['evidence_count'])
            evidence_page, evidence_page_bytes, evidence_page_seconds = get_json('/api/evidence?' + urlencode({'dataset': did, 'issue': selected['id'], 'limit': 100, 'offset': max(0, selected['evidence_count'] - 100)}))
            if evidence_page['total'] != selected['evidence_count']:
                raise AssertionError('Evidence pagination total mismatch')
            report, export_bytes, export_seconds = get_json('/api/export?' + urlencode({'dataset': did, 'format': 'json'}))
            exported_count = sum(len(i['evidence']) for i in report['issues'])
            exported_ids = {e['record_id'] for i in report['issues'] for e in i['evidence']}
            if exported_count != args.rows or len(exported_ids) != args.rows:
                raise AssertionError('Full export lost or duplicated evidence records')
            snapshot_again, _, _ = get_json('/api/dashboard?' + urlencode({'dataset': did}))
            if sum(len(i['evidence']) for i in snapshot_again['issues']) != sampled:
                raise AssertionError('JSON export mutated the bounded dashboard')
            with sqlite3.connect(database) as db:
                stored_feedback = db.execute('SELECT count(*) FROM feedback WHERE dataset_id=?', (did,)).fetchone()[0]
                stored_evidence = db.execute('SELECT count(*) FROM issue_evidence WHERE dataset_id=?', (did,)).fetchone()[0]
            sqlite_files = {p.name.replace('isolated', 'database'): p.stat().st_size for p in temp.glob('isolated.sqlite3*')}
            result = {
                'status': 'passed', 'generated_at_utc': datetime.now(timezone.utc).isoformat(),
                'benchmark_type': 'Single-run end-to-end localhost HTTP integration scale smoke test',
                'dataset': {'provenance': 'Synthetic benchmark fixture, not enterprise observations or a research-quality corpus',
                            'input_records': args.rows, 'unique_records': summary['unique_records'],
                            'duplicate_records_removed': summary['duplicates_removed'], 'product_count': 1,
                            'issue_groups': len(issues), 'text_construction': 'Seven complaint templates with unique case references; dates cycle across45 days; all supporting metadata synthetic'},
                'isolation': {'temporary_database': True, 'temporary_database_removed_after_run': True,
                              'loopback_ephemeral_port': True, 'live_port_8765_used': False, 'seed_data_loaded': False},
                'timings_seconds': {'fixture_generation_and_request_serialization': round(generation_seconds, 6),
                                    'post_import_round_trip': round(import_seconds, 6),
                                    'import_start_to_job_complete': round(until_analysis_complete, 6),
                                    'import_start_to_dashboard_decoded': round(end_to_end_seconds, 6),
                                    'get_dashboard_round_trip': round(dashboard_seconds, 6),
                                    'get_records_page_round_trip': round(records_page_seconds, 6),
                                    'get_evidence_page_round_trip': round(evidence_page_seconds, 6),
                                    'get_full_json_export_round_trip': round(export_seconds, 6),
                                    'server_reported_analysis_seconds': job.get('seconds')},
                'timing_notes': ['Client HTTP round-trip timers end after response bytes are read; response JSON decoding excluded from individual HTTP timers.',
                                 'End-to-end timer starts immediately before POST and ends after dashboard JSON decoding. Fixture generation/serialization and server startup are excluded.',
                                 'Job completion polled every0.1seconds; import-to-completion includes up to a polling interval of delay.',
                                 'server_reported_analysis_seconds is computed by server before its evidence SQLite write; use end-to-end time for the complete pipeline.',
                                 'This is separate from artifacts/metrics.json performance engine-only timing; do not substitute either number for the other.'],
                'payload_bytes': {'import_request': len(body), 'import_response': len(imported_raw),
                                  'dashboard_response': dashboard_bytes, 'records_page_response': records_page_bytes,
                                  'evidence_page_response': evidence_page_bytes, 'full_json_export_response': export_bytes},
                'evidence_storage': {'sqlite_feedback_rows': stored_feedback, 'sqlite_evidence_rows': stored_evidence,
                                     'dashboard_sampled_evidence_rows': sampled, 'per_issue_dashboard_sample_limit': 8,
                                     'dashboard_evidence_total': sum(i['evidence_count'] for i in issues),
                                     'full_export_evidence_rows': exported_count, 'full_export_unique_record_ids': len(exported_ids),
                                     'sqlite_files_bytes_before_shutdown': sqlite_files},
                'paging_checks': {'records_page_rows': len(records_page['records']), 'records_total': records_page['total'],
                                  'evidence_page_rows': len(evidence_page['records']), 'selected_issue_total': evidence_page['total'],
                                  'dashboard_remained_bounded_after_export': True},
                'environment': {'python': platform.python_version(), 'platform': platform.platform(), 'machine': platform.machine()},
                'code_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in [ROOT/'app/server.py', ROOT/'engine/pipeline.py', Path(__file__).resolve()]},
                'claim_limits': ['One synthetic workload on this machine; no concurrent users, deployment guarantee, or accuracy claim.',
                                 'Dashboard size is bounded per issue, not globally: more product/aspect groups increase its size.',
                                 'Full JSON export intentionally contains all evidence and is substantially larger than the dashboard.',
                                 'No metrics.json file changed by this script.'],
                'reproduction_command': 'python3 scripts/benchmark_api.py --rows ' + str(args.rows),
            }
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(result, indent=2) + '\n')
            print(json.dumps({'output': str(args.output), 'rows': args.rows, 'end_to_end_seconds': round(end_to_end_seconds, 3),
                              'dashboard_bytes': dashboard_bytes, 'dashboard_evidence_rows': sampled,
                              'full_export_evidence_rows': exported_count, 'full_export_bytes': export_bytes}), flush=True)
        except Exception:
            log.flush()
            print((temp/'server.log').read_text()[-6000:], file=sys.stderr)
            raise
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
            log.close()


if __name__ == '__main__':
    main()
