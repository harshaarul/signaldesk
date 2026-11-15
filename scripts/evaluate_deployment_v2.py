#!/usr/bin/env python3
"""Measure the actual deployed v2 engine on the complete real electronics corpus.

No gold aspect spans or sentiment labels are supplied to the inference pipeline.
This measures workload execution and extraction coverage, not priority accuracy.
"""
import argparse
import hashlib
import json
import platform
import resource
import sys
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from engine.pipeline import analyze


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--input',type=Path,default=ROOT/'data/public/amazon_100k/normalized_reviews.jsonl')
    parser.add_argument('--output',type=Path,default=ROOT/'artifacts/metrics_v2_real_corpus.json')
    args=parser.parse_args();path=args.input.resolve()
    source_handle=path.open('rb')
    total=sum(1 for line in source_handle if line.strip())
    source_handle.seek(0)
    source_hash=hashlib.sha256()
    last=[0]
    def progress(item):
        if item['processed']-last[0]>=10000 or item['stage']=='complete':
            print(json.dumps(item),flush=True);last[0]=item['processed']
    def rows():
        for line in source_handle:
            source_hash.update(line)
            if line.strip():yield json.loads(line)
    started=time.perf_counter()
    result=analyze(rows(),{'include_records':False,'batch_size':1024},progress_callback=progress)
    elapsed=time.perf_counter()-started
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    rss_mib=rss/(1024*1024) if platform.system()=='Darwin' else rss/1024
    issues=result['issues']
    compact=[]
    for issue in issues[:20]:
        compact.append({k:issue[k] for k in ['id','product_name','brand','aspect','rank','priority_score','tier','complaint_count','mention_count','evidence_count','sentiment_method_counts']})
    examples=[]
    for issue in issues[:8]:
        examples.append({'issue_id':issue['id'],'priority_score':issue['priority_score'],'evidence':issue['evidence'][:2]})
    source_digest=source_hash.hexdigest()
    source_handle.close()
    metrics={'schema_version':'signaldesk.deployment-evaluation.v2','engine_version':result['config']['engine_version'],
             'source':str(path.relative_to(ROOT)),'source_sha256':source_digest,'source_rows':total,
             'runtime':{'python':platform.python_version(),'system':platform.system(),'machine':platform.machine()},
             'elapsed_seconds':elapsed,'records_per_second':total/elapsed,'peak_process_rss_mib':rss_mib,
             'timing_scope':'Single complete run: JSONL parsing and streaming checksum, cached-model initialization, taxonomy extraction, sparse batch inference, exact aggregation and ranking; full issue evidence retained. Output serialization excluded. The checksum is taken from the same open file stream consumed by inference.',
             'model_metadata':result['config']['model_metadata'],'review_model_metadata':result['config']['review_model_metadata'],'analysis_config':result['config'],'summary':result['summary'],
             'returned_processed_records':len(result['records']),'evidence_records':sum(i['evidence_count'] for i in issues),
             'model_direct_decision_fraction':sum(result['summary']['sentiment_decision_counts'].get(k,0) for k in ['tfidf_logistic_regression','electronics_review_tfidf'])/max(1,result['summary']['model_inference_aspects']),
             'priority_tier_counts':{t:sum(i['tier']==t for i in issues) for t in ['critical','high','medium','low']},
             'top_issues':compact,'example_evidence':examples,
             'claim_boundary':'Real-corpus operational measurement. No gold aspect input, no fabricated reviews, no priority ground truth. Gold-aspect benchmark accuracy remains a separate conditional experiment; extracted issues and safety allegations require review.'}
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(metrics,indent=2),encoding='utf-8')
    print(json.dumps({k:metrics[k] for k in ['source_rows','elapsed_seconds','records_per_second','peak_process_rss_mib','evidence_records','model_direct_decision_fraction','summary']},indent=2),flush=True)

if __name__=='__main__':main()
