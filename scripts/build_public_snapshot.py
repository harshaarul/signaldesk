"""Package only the public Amazon analysis, excluding imported data and all decisions."""
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'deployment/snapshot'
OUT.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(prefix='signaldesk-public-') as folder:
    database=Path(folder)/'public.sqlite3'
    with sqlite3.connect('file:'+str(ROOT/'data/signaldesk.sqlite3')+'?mode=ro',uri=True) as source,sqlite3.connect(database) as target:
        source.backup(target)
    with sqlite3.connect(database) as db:
        for table in ('workflow','audit','analysis_jobs'):db.execute('DELETE FROM '+table)
        for table in ('feedback','issue_evidence','issues','datasets'):db.execute('DELETE FROM '+table+' WHERE '+('id' if table=='datasets' else 'dataset_id')+" != 'amazon-100k'")
        db.commit()
        db.execute('PRAGMA journal_mode=DELETE')
        db.execute('VACUUM')
        counts={t:db.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('datasets','feedback','issues','issue_evidence','workflow','audit','analysis_jobs')}
        assert counts=={'datasets':1,'feedback':100500,'issues':13431,'issue_evidence':137331,'workflow':0,'audit':0,'analysis_jobs':0},counts
    archive=Path(folder)/'snapshot.gz'
    with database.open('rb') as src,archive.open('wb') as raw:
        with gzip.GzipFile(filename='',mode='wb',mtime=0,fileobj=raw) as dest:shutil.copyfileobj(src,dest)
    parts=[]
    with archive.open('rb') as src:
        index=0
        while True:
            chunk=src.read(24*1024*1024)
            if not chunk:break
            name='public.part'+str(index).zfill(3);(OUT/name).write_bytes(chunk)
            parts.append({'name':name,'sha256':hashlib.sha256(chunk).hexdigest(),'bytes':len(chunk)});index+=1
    receipt={'counts':counts,'database_sha256':hashlib.file_digest(database.open('rb'),'sha256').hexdigest() if hasattr(hashlib,'file_digest') else hashlib.sha256(database.read_bytes()).hexdigest(),'parts':parts,'source':'Only the previously computed public Amazon corpus. No private uploads, workflow, audit or jobs.'}
    (OUT/'manifest.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps({'counts':counts,'compressed_bytes':archive.stat().st_size,'parts':len(parts)},indent=2))
