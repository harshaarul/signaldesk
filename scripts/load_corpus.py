#!/usr/bin/env python3
"""Import an acquired JSONL corpus atomically, analyze it and record real timings."""
import argparse
import json
from pathlib import Path
import sys
import time
import platform
import resource

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app import server


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path',type=Path)
    parser.add_argument('--metadata',type=Path)
    parser.add_argument('--id',default='amazon-100k')
    parser.add_argument('--name',default='Amazon Electronics · 100,000+ real reviews')
    parser.add_argument('--reanalyze',action='store_true',help='Reanalyze the existing dataset without importing duplicate rows.')
    args=parser.parse_args()
    server.initialize()
    started=time.perf_counter()
    metadata=json.loads(args.metadata.read_text()) if args.metadata else {}
    with server.connect() as db:
        exists=db.execute('SELECT id FROM datasets WHERE id=?',(args.id,)).fetchone()
    if exists and not args.reanalyze:
        parser.error('Dataset already exists; use --reanalyze to recompute it.')
    if not exists:
        server.store_jsonl(args.path,args.name,'public_research',args.id,metadata)
    imported=time.perf_counter()
    print(json.dumps({'stage':'import_complete','seconds':round(imported-started,3)}),flush=True)
    jid=server.schedule_analysis(args.id)
    last_stage=None
    while True:
        with server.connect() as db:
            job=json.loads(db.execute('SELECT payload FROM analysis_jobs WHERE id=?',(jid,)).fetchone()['payload'])
        stage=(job.get('stage'),int(job.get('processed',0)/10000))
        if stage!=last_stage:
            print(json.dumps(job),flush=True); last_stage=stage
        if job['status']=='failed':
            raise RuntimeError(job.get('error'))
        if job['status']=='complete':
            break
        time.sleep(.5)
    finished=time.perf_counter()
    snapshot=server.dataset_analysis(args.id)
    with server.connect() as db:
        evidence_count=db.execute('SELECT count(*) FROM issue_evidence WHERE dataset_id=?',(args.id,)).fetchone()[0]
    proof={'dataset':snapshot['dataset'],'summary':snapshot['summary'],'pipeline':snapshot['pipeline'],
           'import_seconds':round(imported-started,3),'analysis_and_save_seconds':round(finished-imported,3),
           'total_seconds':round(finished-started,3),'evidence_rows_persisted':evidence_count,
           'dashboard_bytes':len(json.dumps(snapshot).encode()),'job':job,
           'reanalysis':bool(exists),
           'peak_process_rss_mib':round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1024**2 if sys.platform=='darwin' else 1024),2),
           'runtime':{'python':platform.python_version(),'platform':platform.platform(),'engine_file_sha256':server.hashlib.sha256((ROOT/'engine/pipeline.py').read_bytes()).hexdigest()},
           'environment':'Local Mac; source review text is real public research data. Historical observations, not live store monitoring.'}
    output=ROOT/'artifacts'/'real_corpus_benchmark.json'
    output.write_text(json.dumps(proof,ensure_ascii=False,indent=2))
    print(json.dumps({'stage':'complete','proof':str(output),'summary':snapshot['summary']}),flush=True)
    server.POOL.shutdown(wait=True)


if __name__=='__main__':
    main()
