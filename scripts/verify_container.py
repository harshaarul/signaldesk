"""Verify the deployment image locally using a disposable password and test volume."""
import argparse
import base64
import json
import os
from pathlib import Path
import secrets
import subprocess
import time
import urllib.error
import urllib.request
import uuid

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--free',action='store_true')
args=parser.parse_args()
name='signaldesk-qa-'+uuid.uuid4().hex[:10]
password=secrets.token_urlsafe(24)
env=dict(os.environ,SIGNALDESK_ACCESS_PASSWORD=password)
auth='Basic '+base64.b64encode(('analyst:'+password).encode()).decode()

def docker(*args):
    return subprocess.check_output(['docker',*args],env=env,text=True,stderr=subprocess.STDOUT).strip()

def request(path,headers=None,body=None):
    req=urllib.request.Request('http://127.0.0.1:18766'+path,headers=headers or {},data=body)
    try:
        with urllib.request.urlopen(req,timeout=15) as response:return response.status,response.read()
    except urllib.error.HTTPError as exc:return exc.code,exc.read()

def ready():
    for _ in range(60):
        try:
            if request('/healthz')[0]==200:return
        except Exception:pass
        time.sleep(1)
    raise RuntimeError('Container did not become healthy')

started=False
try:
    limits=['--memory','512m','--memory-swap','512m','--cpus','0.1','-e','SIGNALDESK_MODE=free'] if args.free else []
    docker('run',*limits,'-d','--name',name,'-p','127.0.0.1:18766:10000','-v',name+':/var/lib/signaldesk','-e','PORT=10000','-e','RENDER_EXTERNAL_HOSTNAME=signaldesk-qa.onrender.com','-e','SIGNALDESK_ACCESS_PASSWORD','signaldesk:handover')
    started=True
    ready()
    checks={'anonymous_app_rejected':request('/')[0]==401,'anonymous_api_rejected':request('/api/datasets')[0]==401,'wrong_password_rejected':request('/api/datasets',{'Authorization':'Basic YmFkOmJhZA=='})[0]==401,'cross_origin_post_rejected':request('/api/import',{'Authorization':auth,'Origin':'https://untrusted.example','Content-Type':'application/json'},b'{}')[0]==403}
    status,raw=request('/api/datasets',{'Authorization':auth})
    assert status==200,(status,raw[:200])
    checks['authenticated_api_works']=True
    checks['corpus_imported']=any(row['id']=='amazon-100k' and row['row_count']==100500 for row in json.loads(raw))
    checks['configured_origin_accepted']=request('/api/datasets',{'Authorization':auth,'Origin':'https://signaldesk-qa.onrender.com'})[0]==200
    if args.free:
        status,raw=request('/api/health',{'Authorization':auth})
        checks['free_limits_disclosed']=status==200 and json.loads(raw)['max_import_rows']==5000
        status,raw=request('/api/dashboard?dataset=amazon-100k',{'Authorization':auth})
        checks['full_precomputed_queue_available']=status==200 and json.loads(raw)['overview']['issue_count']==13431
        status,raw=request('/api/analyze',{'Authorization':auth,'Origin':'https://signaldesk-qa.onrender.com','Content-Type':'application/json'},b'{"dataset_id":"amazon-100k"}')
        checks['full_reanalysis_explicitly_rejected']=status==400 and b'free host limit' in raw
        too_many=json.dumps({'records':[{'text':'Fictional test','id':str(i)} for i in range(5001)]}).encode()
        checks['oversize_import_rejected']=request('/api/import',{'Authorization':auth,'Origin':'https://signaldesk-qa.onrender.com','Content-Type':'application/json'},too_many)[0]==400
    payload=json.dumps({'name':'Fictional deployment test','records':[{'id':'qa1','text':'Battery is poor.','product_id':'QA-FICTIONAL','brand':'Fictional test'}]}).encode()
    status,raw=request('/api/import',{'Authorization':auth,'Origin':'https://signaldesk-qa.onrender.com','Content-Type':'application/json'},payload)
    assert status==201,(status,raw[:200])
    fixture=json.loads(raw)['dataset_id'];checks['authenticated_import_works']=True
    docker('restart',name)
    ready()
    status,raw=request('/api/datasets',{'Authorization':auth});assert status==200
    checks['import_persisted_after_restart']=any(row['id']==fixture and row['row_count']==1 for row in json.loads(raw))
    assert all(checks.values()),checks
    receipt={'status':'passed','scope':'Local Linux ARM64 Docker verification; not a live Render deployment, cloud memory or concurrent-user test.','free_host_mode':args.free,'memory_limit_mib':512 if args.free else None,'checks':checks,'image_id':docker('image','inspect','signaldesk:handover','--format','{{.Id}}')}
    (ROOT/('artifacts/free_deployment_verification.json' if args.free else 'artifacts/deployment_verification.json')).write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt,indent=2))
finally:
    if started:
        docker('stop',name)
        docker('rm',name)
        docker('volume','rm',name)
