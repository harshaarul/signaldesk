"""HTTP integration regressions for the local SignalDesk server.

Run with: python3 -m unittest discover -s tests -p 'test_server.py' -v
Uses only the standard library, a temporary SQLite database, and loopback HTTP.
"""
from __future__ import annotations

import csv
import fcntl
import http.client
import io
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
MISSING = object()


class ServerIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='signaldesk-test-')
        cls.database = Path(cls.tmp.name) / 'test.sqlite3'
        cls.log = open(Path(cls.tmp.name) / 'server.log', 'a+')
        cls.start_server()

    @classmethod
    def start_server(cls):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            cls.port = sock.getsockname()[1]
        env = dict(os.environ, SIGNALDESK_DB=str(cls.database))
        cls.process = subprocess.Popen(
            [sys.executable, '-m', 'app.server', '--no-seed', '--port', str(cls.port)],
            cwd=ROOT, env=env, stdout=cls.log, stderr=cls.log,
        )
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if cls.process.poll() is not None:
                cls.log.flush()
                raise RuntimeError('Server exited during startup: ' + Path(cls.log.name).read_text())
            try:
                status, _, body = cls.request('GET', '/api/health')
                if status == 200 and body.get('status') == 'ok':
                    return
            except (ConnectionError, OSError):
                pass
            time.sleep(.03)
        raise RuntimeError('Server did not become healthy within ten seconds')

    @classmethod
    def stop_server(cls):
        cls.process.terminate()
        try:
            cls.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            cls.process.kill()
            cls.process.wait(timeout=5)

    @classmethod
    def tearDownClass(cls):
        cls.stop_server()
        cls.log.close()
        cls.tmp.cleanup()

    @classmethod
    def request(cls, method, path, payload=MISSING, headers=None):
        hdr = dict(headers or {})
        body = None
        if payload is not MISSING:
            body = json.dumps(payload).encode('utf-8')
            hdr.setdefault('Content-Type', 'application/json')
        conn = http.client.HTTPConnection('127.0.0.1', cls.port, timeout=5)
        try:
            conn.request(method, path, body=body, headers=hdr)
            response = conn.getresponse()
            raw = response.read().decode('utf-8')
            out_headers = dict(response.getheaders())
            result = json.loads(raw) if 'application/json' in response.getheader('Content-Type', '') else raw
            return response.status, out_headers, result
        finally:
            conn.close()

    def create_dataset(self, rows=None, name='Integration fixture'):
        if rows is None:
            rows = [{'id': 'r1', 'text': 'The battery drains after one hour.',
                     'product_id': 'P1', 'product_name': 'Laptop A', 'brand': 'Example',
                     'source': 'support', 'created_at': '2026-10-01', 'customer_id': 'C1'}]
        status, _, result = self.request('POST', '/api/import', {'name': name, 'records': rows})
        self.assertEqual(status, 201, result)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            code, _, job = self.request('GET', '/api/jobs/' + result['job_id'])
            self.assertEqual(code, 200)
            if job['status'] == 'complete':
                return result['dataset_id']
            self.assertNotEqual(job['status'], 'failed', job)
            time.sleep(.03)
        self.fail('Analysis did not finish within fifteen seconds')

    def dashboard(self, did):
        code, _, body = self.request('GET', '/api/dashboard?' + urlencode({'dataset': did}))
        self.assertEqual(code, 200, body)
        return body

    def test_import_is_atomic_when_any_row_is_invalid(self):
        _, _, before = self.request('GET', '/api/datasets')
        bad_sets = [
            [{'id': 'a', 'text': 'The battery is poor.'}, {'id': 'b', 'text': ''}],
            [{'id': 'a', 'text': 'The battery is poor.'}, {'id': 'a', 'text': 'The screen is broken.'}],
            [{'id': 'a', 'text': 'The battery is poor.'}, {'id': 'b', 'text': 'The screen is broken.', 'rating': 6}],
            [{'id': 'a', 'text': 'The battery is poor.'}, {'id': 'b', 'text': 'The screen is broken.', 'created_at': 'not a date'}],
        ]
        for rows in bad_sets:
            with self.subTest(rows=rows):
                status, _, body = self.request('POST', '/api/import', {'records': rows})
                self.assertEqual(status, 400, body)
        _, _, after = self.request('GET', '/api/datasets')
        self.assertEqual(len(after), len(before))
        with sqlite3.connect(self.database) as db:
            orphans = db.execute('SELECT count(*) FROM feedback WHERE dataset_id NOT IN (SELECT id FROM datasets)').fetchone()[0]
        self.assertEqual(orphans, 0)

    def test_import_rejects_nonobject_payload_and_nonstrings(self):
        for payload in [[], None, {'csv': 123}, {'records': [{'text': ['not', 'text']}]}, {'records': [{'text': {'bad': 'shape'}}]}, {'records': [{'text': 'Battery broken.', 'custom': float('nan')}]}]:
            with self.subTest(payload=payload):
                code, _, body = self.request('POST', '/api/import', payload)
                self.assertEqual(code, 400, body)

    def test_csv_import_and_literal_search_paging(self):
        content = 'id,text,product_id\nA,"Battery poor at 100%",P\nB,"Screen broken at 100x",P\nC,"Keyboard poor",P\n'
        code, _, result = self.request('POST', '/api/import', {'csv': content})
        self.assertEqual(code, 201, result)
        query = {'dataset': result['dataset_id'], 'limit': 2, 'offset': 1}
        code, _, page = self.request('GET', '/api/records?' + urlencode(query))
        self.assertEqual(code, 200)
        self.assertEqual(page['total'], 3)
        self.assertEqual([r['id'] for r in page['records']], ['B', 'C'])
        code, _, match = self.request('GET', '/api/records?' + urlencode({'dataset': result['dataset_id'], 'q': '100%'}))
        self.assertEqual(code, 200)
        self.assertEqual([r['id'] for r in match['records']], ['A'])
        _, _, capped = self.request('GET', '/api/records?' + urlencode({'dataset': result['dataset_id'], 'limit': 5000, 'offset': -2}))
        self.assertEqual(capped['limit'], 100)
        self.assertEqual(capped['offset'], 0)

    def test_contact_redaction_covers_aliases_in_persisted_payload(self):
        email = 'private.person@example.com'
        phone = '+91 98765 43210'
        did = self.create_dataset([{'review': 'Battery broken. Contact ' + email + ' or ' + phone}])
        _, _, data = self.request('GET', '/api/records?' + urlencode({'dataset': did}))
        rendered = json.dumps(data)
        self.assertNotIn(email, rendered)
        self.assertNotIn(phone, rendered)
        with sqlite3.connect(self.database) as db:
            payload = db.execute('SELECT payload FROM feedback WHERE dataset_id=?', (did,)).fetchone()[0]
        self.assertNotIn(email, payload)
        self.assertNotIn(phone, payload)

    def test_missing_import_metadata_does_not_earn_completeness_credit(self):
        did = self.create_dataset([{'text': 'The battery drains rapidly.'}])
        issue = self.dashboard(did)['issues'][0]
        self.assertAlmostEqual(issue['evidence_completeness'], .2)
        self.assertIsNone(issue['trend']['anchor_date'])

    def test_origin_rejection_and_same_origin_acceptance(self):
        payload = {'records': [{'text': 'The battery is poor.'}]}
        for origin in ['https://untrusted.example', 'null', 'http://localhost:9']:
            with self.subTest(origin=origin):
                code, _, _ = self.request('POST', '/api/import', payload, {'Origin': origin})
                self.assertEqual(code, 403)
        code, _, result = self.request('POST', '/api/import', payload, {'Origin': f'http://127.0.0.1:{self.port}'})
        self.assertEqual(code, 201, result)

    def test_content_length_limits_are_rejected_before_body_read(self):
        code, _, body = self.request('POST', '/api/import', {}, {'Content-Length': '-1'})
        self.assertEqual(code, 400, body)
        code, _, body = self.request('POST', '/api/import', {}, {'Content-Length': str(128 * 1024 * 1024 + 1)})
        self.assertEqual(code, 413, body)

    def test_host_header_cannot_bypass_origin_guard(self):
        headers = {'Host': f'untrusted.example:{self.port}', 'Origin': f'http://untrusted.example:{self.port}'}
        code, _, _ = self.request('POST', '/api/import', {'records': [{'text': 'The battery is poor.'}]}, headers)
        self.assertIn(code, (400, 403))
        code, _, _ = self.request('GET', '/api/datasets', headers=headers)
        self.assertIn(code, (400, 403))

    def test_exports_escape_formulas_html_and_honor_brand_filter(self):
        rows = [
            {'id': 'a', 'text': 'The battery is broken.', 'product_id': 'P1', 'product_name': '=1+1', 'brand': '@SUM(1,1)'},
            {'id': 'b', 'text': 'The screen is broken.', 'product_id': 'P2', 'product_name': '\n=1+1', 'brand': 'Other'},
        ]
        did = self.create_dataset(rows)
        issue = self.dashboard(did)['issues'][0]
        code, _, _ = self.request('POST', '/api/workflow', {'dataset_id': did, 'issue_id': issue['id'], 'status': 'assigned', 'owner': '+1+1', 'note': '<script>alert(1)</script>'})
        self.assertEqual(code, 200)
        code, headers, content = self.request('GET', '/api/export?' + urlencode({'dataset': did, 'format': 'csv'}))
        self.assertEqual(code, 200)
        self.assertIn('attachment;', headers['Content-Disposition'])
        exported = list(csv.DictReader(io.StringIO(content)))
        self.assertEqual(len(exported), 2)
        for r in exported:
            self.assertTrue(r['product'].startswith("'"), r)
            if r['brand'].startswith('@'):
                self.fail('Formula-like brand was not escaped')
            if r['status'] == 'open':
                self.assertEqual(r['owner'], '')
                self.assertEqual(r['due_date'], '')
            elif r['owner']:
                self.assertTrue(r['owner'].startswith("'"), r)
        code, _, html = self.request('GET', '/api/export?' + urlencode({'dataset': did, 'format': 'html'}))
        self.assertEqual(code, 200)
        self.assertNotIn('<script>', html)
        self.assertIn('&lt;script&gt;', html)
        _, _, filtered = self.request('GET', '/api/export?' + urlencode({'dataset': did, 'brand': 'Other'}))
        self.assertEqual(len(filtered['issues']), 1)
        self.assertEqual(filtered['issues'][0]['brand'], 'Other')
        _,_,raw=self.request('GET','/api/export?'+urlencode({'dataset':did,'brand':'Other','format':'reviews'}))
        raw_rows=list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(len(raw_rows),1)
        self.assertEqual(raw_rows[0]['brand'],'Other')

    def test_evidence_pagination_and_json_export_preserve_complete_trace(self):
        aspects = [
            'The battery drains rapidly', 'The charger stopped working',
            'The fan is noisy', 'The screen is broken',
            'The keyboard is unresponsive', 'The wi-fi disconnects',
            'The package arrived late',
        ]
        rows = [
            {'id': f'CASE-{i:04d}', 'text': aspects[i % 7] + f'. Case reference SD-{i:04d}.',
             'product_id': 'PAGED-PRODUCT', 'source': 'support_ticket'}
            for i in range(357)
        ]
        did = self.create_dataset(rows)
        snapshot = self.dashboard(did)
        self.assertEqual(snapshot['summary']['unique_records'], 357)
        self.assertEqual(len(snapshot['issues']), 7)
        self.assertEqual(sum(len(i['evidence']) for i in snapshot['issues']), 56)
        self.assertEqual(sum(i['evidence_count'] for i in snapshot['issues']), 357)
        self.assertNotIn('records', snapshot)
        self.assertLess(len(json.dumps(snapshot).encode()), 100_000)
        all_expected = {r['id'] for r in rows}
        paged_ids = set()
        for issue in snapshot['issues']:
            self.assertEqual(len(issue['evidence']), 8)
            self.assertEqual(issue['evidence_count'], 51)
            issue_records = []
            for offset in range(0, 51, 17):
                query = {'dataset': did, 'issue': issue['id'], 'limit': 17, 'offset': offset}
                code, _, page = self.request('GET', '/api/evidence?' + urlencode(query))
                self.assertEqual(code, 200, page)
                self.assertEqual(page['total'], 51)
                self.assertEqual(page['offset'], offset)
                issue_records.extend(page['records'])
            ids = [r['record_id'] for r in issue_records]
            self.assertEqual(len(ids), len(set(ids)))
            self.assertEqual(issue['evidence'], issue_records[:8])
            paged_ids.update(ids)
            _, _, tail = self.request('GET', '/api/evidence?' + urlencode({'dataset': did, 'issue': issue['id'], 'offset': 1000}))
            self.assertEqual(tail['records'], [])
            self.assertEqual(tail['total'], 51)
        self.assertEqual(paged_ids, all_expected)
        issue_id = snapshot['issues'][0]['id']
        _, _, clamped = self.request('GET', '/api/evidence?' + urlencode({'dataset': did, 'issue': issue_id, 'limit': 999, 'offset': -1}))
        self.assertEqual(clamped['limit'], 100)
        self.assertEqual(clamped['offset'], 0)
        code, _, report = self.request('GET', '/api/export?' + urlencode({'dataset': did, 'format': 'json'}))
        self.assertEqual(code, 200, report)
        self.assertEqual(sum(len(i['evidence']) for i in report['issues']), 357)
        self.assertEqual({e['record_id'] for i in report['issues'] for e in i['evidence']}, all_expected)
        # Expanding an export must not mutate the stored bounded dashboard snapshot.
        self.assertEqual(sum(len(i['evidence']) for i in self.dashboard(did)['issues']), 56)
        with sqlite3.connect(self.database) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM issue_evidence WHERE dataset_id=?', (did,)).fetchone()[0], 357)

    def test_workflow_persists_after_server_restart(self):
        did = self.create_dataset()
        issue = self.dashboard(did)['issues'][0]
        payload = {'dataset_id': did, 'issue_id': issue['id'], 'status': 'assigned', 'owner': 'Test owner', 'note': 'Awaiting diagnostics.', 'due_date': '2026-11-02'}
        code, _, result = self.request('POST', '/api/workflow', payload)
        self.assertEqual(code, 200, result)
        self.stop_server()
        self.start_server()
        workflow = self.dashboard(did)['issues'][0]['workflow']
        for key in ['status', 'owner', 'note', 'due_date']:
            self.assertEqual(workflow[key], payload[key])
        code, _, audit = self.request('GET', '/api/audit?' + urlencode({'dataset': did}))
        self.assertEqual(code, 200)
        self.assertEqual(audit[0]['action'], 'workflow_update')
        self.assertEqual(json.loads(audit[0]['payload'])['owner'], 'Test owner')

    def test_workflow_validation_and_static_path_boundary(self):
        did = self.create_dataset()
        iid = self.dashboard(did)['issues'][0]['id']
        code, _, _ = self.request('POST', '/api/workflow', {'dataset_id': did, 'issue_id': iid, 'status': 'deleted'})
        self.assertEqual(code, 400)
        code, _, _ = self.request('POST', '/api/workflow', {'dataset_id': did, 'issue_id': 'missing', 'status': 'resolved'})
        self.assertEqual(code, 404)

    def test_many_products_have_bounded_dashboard_and_complete_filtered_queue(self):
        rows=[{'id':f'R-{i}', 'text':'Battery broken and cannot hold charge.',
               'product_id':f'P-{i:03d}', 'product_name':f'Computer {i:03d}',
               'brand':'North' if i%2 else 'South'} for i in range(125)]
        did=self.create_dataset(rows)
        data=self.dashboard(did)
        self.assertGreaterEqual(data['issues_total'],125)
        self.assertEqual(len(data['issues']),20)
        self.assertEqual(sum(data['overview']['tier_counts'].values()),data['issues_total'])
        self.assertLess(len(json.dumps(data).encode()),180000)
        _,_,page=self.request('GET','/api/issues?'+urlencode({'dataset':did,'offset':100,'limit':100,'brand':'South'}))
        self.assertTrue(all(x['brand']=='South' for x in page['items']))
        _,_,first=self.request('GET','/api/issues?'+urlencode({'dataset':did,'offset':0,'limit':100,'brand':'South'}))
        self.assertEqual(len(first['items'])+len(page['items']),page['total'])
        _,_,found=self.request('GET','/api/issues?'+urlencode({'dataset':did,'q':'Computer 124'}))
        self.assertGreaterEqual(found['total'],1)
        iid=found['items'][0]['id']
        code,_,detail=self.request('GET','/api/issue?'+urlencode({'dataset':did,'id':iid}))
        self.assertEqual(code,200)
        self.assertEqual(detail['product_id'],'P-124')
        code,_,_=self.request('POST','/api/workflow',{'dataset_id':did,'issue_id':iid,'status':'resolved'})
        self.assertEqual(code,200)
        _,_,resolved=self.request('GET','/api/issues?'+urlencode({'dataset':did,'status':'resolved'}))
        self.assertEqual(resolved['total'],1)
        self.assertEqual(resolved['items'][0]['id'],iid)
        _,_,export=self.request('GET','/api/export?'+urlencode({'dataset':did,'format':'csv'}))
        self.assertEqual(len(list(csv.DictReader(io.StringIO(export)))),data['issues_total'])

    def test_source_review_export_and_job_history_survive_restart(self):
        rows=[{'id':'unicode1','text':'The café speaker sounds broken.','product_id':'A'},
              {'id':'unicode2','text':'The screen is excellent.','product_id':'B'}]
        did=self.create_dataset(rows)
        code,headers,body=self.request('GET','/api/export?'+urlencode({'dataset':did,'format':'reviews'}))
        self.assertEqual(code,200)
        self.assertEqual(int(headers['Content-Length']),len(body.encode('utf-8')))
        self.assertEqual(len(list(csv.DictReader(io.StringIO(body)))),2)
        with sqlite3.connect(self.database) as db:
            jid=db.execute('SELECT id FROM analysis_jobs WHERE dataset_id=?',(did,)).fetchone()[0]
        self.stop_server(); self.start_server()
        code,_,job=self.request('GET','/api/jobs/'+jid)
        self.assertEqual(code,200)
        self.assertEqual(job['status'],'complete')
        code, _, _ = self.request('GET', '/%2e%2e/engine/pipeline.py')
        self.assertEqual(code, 404)

    def test_other_process_preserves_live_job_and_reuses_atomic_claim(self):
        with open(str(self.database)+'.analysis.lock','a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            code,_,imported=self.request('POST','/api/import',{'records':[{'text':'Battery broken.'}]})
            self.assertEqual(code,201)
            script='from app import server; server.initialize(); print(server.schedule_analysis('+repr(imported['dataset_id'])+'))'
            child=subprocess.run([sys.executable,'-c',script],cwd=ROOT,env=dict(os.environ,SIGNALDESK_DB=str(self.database)),capture_output=True,text=True,timeout=10)
            self.assertEqual(child.returncode,0,child.stderr)
            self.assertEqual(child.stdout.strip(),imported['job_id'])
            _,_,job=self.request('GET','/api/jobs/'+imported['job_id'])
            self.assertEqual(job['status'],'queued')
            fcntl.flock(lock,fcntl.LOCK_UN)
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            _,_,job=self.request('GET','/api/jobs/'+imported['job_id'])
            if job['status']=='complete': break
            self.assertNotEqual(job['status'],'failed',job)
            time.sleep(.03)
        self.assertEqual(job['status'],'complete')

    def test_dead_job_owner_is_reclaimed_without_restarting_service(self):
        did=self.create_dataset()
        retired=subprocess.Popen([sys.executable,'-c','pass']); retired.wait()
        dead={'id':'dead-'+did,'dataset_id':did,'status':'running','owner_pid':retired.pid}
        with sqlite3.connect(self.database) as db:
            db.execute('INSERT INTO analysis_jobs VALUES(?,?,?,?)',(dead['id'],did,'running',json.dumps(dead)))
        code,_,result=self.request('POST','/api/analyze',{'dataset_id':did})
        self.assertEqual(code,202)
        self.assertNotEqual(result['job_id'],dead['id'])
        _,_,prior=self.request('GET','/api/jobs/'+dead['id'])
        self.assertEqual(prior['status'],'retried')

    def test_application_reanalysis_cannot_truncate_evidence_via_engine_option(self):
        did=self.create_dataset([{'id':str(i),'product_id':'P','text':f'Battery broken. Case reference SD-{i:04d}.'} for i in range(12)])
        code,_,result=self.request('POST','/api/analyze',{'dataset_id':did,'config':{'evidence_limit':1}})
        self.assertEqual(code,202)
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            _,_,job=self.request('GET','/api/jobs/'+result['job_id'])
            if job['status']=='complete': break
            self.assertNotEqual(job['status'],'failed',job)
            time.sleep(.03)
        self.assertEqual(job['status'],'complete')
        _,_,evidence=self.request('GET','/api/evidence?'+urlencode({'dataset':did,'issue':'P:battery','limit':100}))
        self.assertEqual(evidence['total'],12)
        self.assertEqual(len(evidence['records']),12)


if __name__ == '__main__':
    unittest.main()
