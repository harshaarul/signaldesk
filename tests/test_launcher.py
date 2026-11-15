"""Launcher regressions for unsupported runtimes and safe project discovery."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT=Path(__file__).resolve().parents[1]

class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='signaldesk launcher ')
        self.folder=Path(self.tmp.name)
        self.script=self.folder/'Open_SignalDesk.command'
        shutil.copy2(ROOT/'Open_SignalDesk.command',self.script)

    def tearDown(self):self.tmp.cleanup()

    def minimal_project(self):
        for name in ('app/server.py','requirements.txt','engine/pipeline.py','artifacts/model_sentiment.joblib','artifacts/model_review_sentiment.joblib','artifacts/model_sentiment_card.json','artifacts/model_review_sentiment_card.json','data/public/amazon_100k/provenance.json'):
            p=self.folder/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('')

    def run_launcher(self,*args,env=None):
        return subprocess.run(['/bin/bash',str(self.script),*args],capture_output=True,text=True,stdin=subprocess.DEVNULL,env=env,timeout=20)

    def test_incomplete_download_fails_before_installing(self):
        result=self.run_launcher('--setup-only')
        self.assertNotEqual(result.returncode,0)
        self.assertIn('extracted SignalDesk folder',result.stdout+result.stderr)
        self.assertFalse((self.folder/'.venv').exists())

    def test_no_compatible_python_attempts_managed_download_and_reports_network_failure(self):
        self.minimal_project()
        tools=self.folder/'fake-tools';tools.mkdir()
        for name,body in [('python3','exit 1'),('uv','echo "managed-download-request: $*"; exit 7')]:
            p=tools/name;p.write_text('#!/bin/sh\n'+body+'\n');p.chmod(0o755)
        env=dict(os.environ,PATH=str(tools)+':/usr/bin:/bin:/usr/sbin:/sbin')
        result=self.run_launcher('--setup-only',env=env)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('managed-download-request: python install 3.12 --no-bin',result.stdout)
        self.assertIn('SignalDesk could not finish',result.stdout)
        self.assertFalse((self.folder/'.signaldesk/setup.lock').exists())

    def test_stale_setup_lock_does_not_block_recovery(self):
        self.minimal_project()
        lock=self.folder/'.signaldesk/setup.lock';lock.mkdir(parents=True);(lock/'pid').write_text('99999999')
        tools=self.folder/'fake-tools';tools.mkdir()
        for name,body in [('python3','exit 1'),('uv','echo "reached-download-after-stale-lock"; exit 7')]:
            p=tools/name;p.write_text('#!/bin/sh\n'+body+'\n');p.chmod(0o755)
        result=self.run_launcher('--setup-only',env=dict(os.environ,PATH=str(tools)+':/usr/bin:/bin:/usr/sbin:/sbin'))
        self.assertNotEqual(result.returncode,0)
        self.assertIn('reached-download-after-stale-lock',result.stdout)
        self.assertFalse(lock.exists())

    def test_unexpected_venv_folder_is_never_cleared(self):
        self.minimal_project()
        marker=self.folder/'.venv/my-file.txt';marker.parent.mkdir();marker.write_text('keep')
        tools=self.folder/'fake-tools';tools.mkdir()
        p=tools/'python3.12';p.write_text('#!/bin/sh\nexit 0\n');p.chmod(0o755)
        result=self.run_launcher('--setup-only',env=dict(os.environ,PATH=str(tools)+':/usr/bin:/bin:/usr/sbin:/sbin'))
        self.assertNotEqual(result.returncode,0)
        self.assertIn('unexpected folder',result.stdout)
        self.assertEqual(marker.read_text(),'keep')

    def test_reuses_ready_server_and_opens_browser_after_health_check(self):
        self.minimal_project()
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                data=json.dumps({'status':'ok','version':'2.0.0','max_import_rows':250000}).encode()
                self.send_response(200);self.end_headers();self.wfile.write(data)
            def log_message(self,*args):pass
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        opener=self.folder/'browser stub';out=self.folder/'opened.txt'
        opener.write_text('#!/bin/sh\nprintf "%s" "$1" > "$SIGNALDESK_TEST_OPEN_LOG"\n');opener.chmod(0o755)
        try:
            result=self.run_launcher('--port',str(server.server_port),env=dict(os.environ,SIGNALDESK_BROWSER=str(opener),SIGNALDESK_TEST_OPEN_LOG=str(out)))
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(out.read_text(),'http://127.0.0.1:'+str(server.server_port))
            self.assertFalse((self.folder/'.venv').exists())
        finally:server.shutdown();server.server_close();thread.join()

    def test_downloaded_launcher_finds_neighboring_project_folder(self):
        root=self.folder/'SignalDesk';(root/'app').mkdir(parents=True)
        (root/'app/server.py').write_text('');(root/'requirements.txt').write_text('')
        result=self.run_launcher('--setup-only')
        self.assertIn('extracted project is incomplete',result.stdout)
        self.assertIn('Project: '+str(root),result.stdout)
        self.assertFalse((self.folder/'.signaldesk').exists())

    def test_update_folder_resolves_project_without_a_dependency_on_update_path(self):
        project=self.folder/'SignalDesk';(project/'app').mkdir(parents=True)
        (project/'app/server.py').write_text('');(project/'requirements.txt').write_text('')
        update=self.folder/'SignalDesk_Launcher_Update';update.mkdir()
        shutil.copy2(self.script,update/self.script.name)
        result=subprocess.run(['/bin/bash',str(update/self.script.name),'--setup-only'],capture_output=True,text=True,stdin=subprocess.DEVNULL,timeout=10)
        self.assertIn('Project: '+str(project)+'\n',result.stdout)
        self.assertNotIn('SignalDesk_Launcher_Update/../',result.stdout)
