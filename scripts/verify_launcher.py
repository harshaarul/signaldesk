"""Opt-in fresh-Mac launcher verification; downloads a private runtime into a disposable folder."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import tempfile
import time
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
started=time.monotonic()
checks={}
with tempfile.TemporaryDirectory(prefix='signaldesk fresh Mac ') as temporary:
    root=Path(temporary)/'SignalDesk';root.mkdir()
    for name in ('Open_SignalDesk.command','requirements.txt'):shutil.copy2(ROOT/name,root/name)
    for name in ('app','engine'):shutil.copytree(ROOT/name,root/name,ignore=shutil.ignore_patterns('__pycache__'))
    (root/'artifacts').mkdir()
    for name in ('model_sentiment.joblib','model_review_sentiment.joblib','model_sentiment_card.json','model_review_sentiment_card.json'):shutil.copy2(ROOT/'artifacts'/name,root/'artifacts'/name)
    data=root/'data/public/amazon_100k';data.mkdir(parents=True)
    for name in ('normalized_reviews.jsonl.gz','provenance.json'):shutil.copy2(ROOT/'data/public/amazon_100k'/name,data/name)
    shims=Path(temporary)/'tools';shims.mkdir()
    shim=shims/'python3';shim.write_text('#!/bin/sh\necho "simulated unsupported default Python 3.14" >&2\nexit 1\n');shim.chmod(0o755)
    env=dict(os.environ,PATH=str(shims)+':/usr/bin:/bin:/usr/sbin:/sbin',SIGNALDESK_DB=str(root/'data/qa.sqlite3'))
    update=Path(temporary)/'SignalDesk_Launcher_Update';update.mkdir()
    shutil.copy2(ROOT/'Open_SignalDesk.command',update/'Open_SignalDesk.command')
    command=['/bin/bash',str(update/'Open_SignalDesk.command')]
    log=Path(temporary)/'verification.log'
    with log.open('w') as output:
        result=subprocess.run(command+['--setup-only'],env=env,stdout=output,stderr=subprocess.STDOUT,timeout=600)
    if result.returncode:raise RuntimeError(log.read_text()[-12000:])
    text=log.read_text()
    checks['unsupported_default_python_bootstrapped']=('Downloading private Python 3.12' in text and 'Downloading the Python setup utility' in text)
    python=root/'.venv/bin/python'
    version=subprocess.check_output([str(python),'-c','import sys; print(".".join(map(str,sys.version_info[:3])))'],text=True).strip()
    checks['private_python_312_installed']=version.startswith('3.12.')
    checks['compressed_data_restored']=(data/'normalized_reviews.jsonl').is_file()
    module=Path(subprocess.check_output([str(python),'-c','import threadpoolctl; print(threadpoolctl.__file__)'],text=True).strip())
    assert root/'.venv' in module.parents
    module.unlink()
    with log.open('a') as output:
        result=subprocess.run(command+['--setup-only'],env=dict(env,UV_OFFLINE='1'),stdout=output,stderr=subprocess.STDOUT,timeout=90)
    if result.returncode:raise RuntimeError(log.read_text()[-12000:])
    subprocess.run([str(python),'-c','import threadpoolctl,numpy,scipy,sklearn,joblib'],check=True)
    checks['broken_dependency_repaired_from_cache']=True
    with socket.socket() as port_socket:
        port_socket.bind(('127.0.0.1',0));port=port_socket.getsockname()[1]
    opener=Path(temporary)/'browser opener';opened=Path(temporary)/'opened.txt'
    opener.write_text('#!/bin/sh\ncurl --fail --max-time 5 -s "$1/api/health" > "$SIGNALDESK_TEST_HEALTH" || exit 1\nprintf "%s" "$1" > "$SIGNALDESK_TEST_OPEN_LOG"\n');opener.chmod(0o755)
    env.update(SIGNALDESK_BROWSER=str(opener),SIGNALDESK_TEST_OPEN_LOG=str(opened),SIGNALDESK_TEST_HEALTH=str(Path(temporary)/'health.json'))
    with log.open('a') as output:
        process=subprocess.Popen(command+['--port',str(port),'--no-seed'],env=env,stdout=output,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            for _ in range(120):
                if process.poll() is not None:raise RuntimeError(log.read_text()[-10000:])
                if opened.exists() and opened.read_text():break
                time.sleep(.25)
            else:raise RuntimeError('Browser callback never observed a ready server: '+log.read_text()[-10000:])
            checks['browser_opened_only_after_http_ready']=json.loads((Path(temporary)/'health.json').read_text())['status']=='ok'
            checks['requested_port_used']=opened.read_text()=='http://127.0.0.1:'+str(port)
            result=subprocess.run(command+['--port',str(port),'--no-browser'],env=env,stdout=output,stderr=subprocess.STDOUT,timeout=20)
            checks['second_click_reuses_running_server']=result.returncode==0 and process.poll() is None
        finally:
            if process.poll() is None:os.killpg(process.pid,signal.SIGTERM)
            process.wait(timeout=20)
    try:
        urllib.request.urlopen('http://127.0.0.1:'+str(port)+'/api/health',timeout=2)
        checks['closing_launcher_stops_its_server']=False
    except Exception:checks['closing_launcher_stops_its_server']=True
    checks['models_not_retrained']=all(hashlib.sha256((root/'artifacts'/name).read_bytes()).digest()==hashlib.sha256((ROOT/'artifacts'/name).read_bytes()).digest() for name in ('model_sentiment.joblib','model_review_sentiment.joblib'))
    assert all(checks.values()),checks
    receipt={'status':'passed','scenario':'Disposable project with spaces in its path; launcher in a neighboring update folder; no venv or uv; unsupported default Python shim; real official downloads and pinned package installation. Browser opener callback verifies HTTP health before recording its URL.','python':version,'elapsed_seconds':round(time.monotonic()-started,2),'checks':checks,'launcher_sha256':hashlib.sha256((root/'Open_SignalDesk.command').read_bytes()).hexdigest()}
    (ROOT/'artifacts/launcher_verification.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt,indent=2))
