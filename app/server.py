"""SignalDesk: offline feedback triage, persistent workflow, and evidence exports.

Run `python -m app.server`. The service intentionally binds to loopback.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
import csv
import fcntl
from datetime import datetime, timezone
import hashlib
import html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import threading
import time
from urllib.parse import parse_qs, unquote, urlparse
import uuid

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / 'app' / 'static'
DB_PATH = Path(os.environ.get('SIGNALDESK_DB', ROOT / 'data' / 'signaldesk.sqlite3'))
MAX_BYTES = 128 * 1024 * 1024
MAX_ROWS = 250000
POOL = ThreadPoolExecutor(max_workers=1, thread_name_prefix='analysis')
JOBS: dict = {}
LOCK = threading.Lock()


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def connect():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    return conn


def initialize():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        db.execute('PRAGMA journal_mode=WAL')
        db.executescript('''
        CREATE TABLE IF NOT EXISTS datasets (
          id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL,
          created_at TEXT NOT NULL, row_count INTEGER NOT NULL DEFAULT 0,
          version INTEGER NOT NULL DEFAULT 1, analyzed_version INTEGER DEFAULT 0,
          analysis TEXT, config TEXT DEFAULT '{}', error TEXT);
        CREATE TABLE IF NOT EXISTS feedback (
          dataset_id TEXT NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
          id TEXT NOT NULL, text TEXT NOT NULL, product_id TEXT, brand TEXT,
          source TEXT, created_at TEXT, payload TEXT NOT NULL,
          PRIMARY KEY(dataset_id,id));
        CREATE INDEX IF NOT EXISTS feedback_product ON feedback(dataset_id,product_id);
        CREATE TABLE IF NOT EXISTS issue_evidence (
          dataset_id TEXT NOT NULL REFERENCES datasets(id), issue_id TEXT NOT NULL,
          position INTEGER NOT NULL, record_id TEXT NOT NULL, payload TEXT NOT NULL,
          PRIMARY KEY(dataset_id,issue_id,position));
        CREATE TABLE IF NOT EXISTS workflow (
          dataset_id TEXT NOT NULL REFERENCES datasets(id), issue_id TEXT NOT NULL,
          status TEXT NOT NULL, owner TEXT DEFAULT '', note TEXT DEFAULT '',
          due_date TEXT DEFAULT '', updated_at TEXT NOT NULL,
          PRIMARY KEY(dataset_id,issue_id));
        CREATE TABLE IF NOT EXISTS audit (
          id INTEGER PRIMARY KEY AUTOINCREMENT, dataset_id TEXT, issue_id TEXT,
          action TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS issues (
          dataset_id TEXT NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
          id TEXT NOT NULL, rank INTEGER, product_id TEXT, product_name TEXT,
          brand TEXT, aspect TEXT, title TEXT, tier TEXT, score REAL,
          complaints INTEGER, negative_ratio REAL, completeness REAL, payload TEXT NOT NULL,
          PRIMARY KEY(dataset_id,id));
        CREATE INDEX IF NOT EXISTS issues_rank ON issues(dataset_id,rank);
        CREATE INDEX IF NOT EXISTS issues_tier ON issues(dataset_id,tier,rank);
        CREATE INDEX IF NOT EXISTS issues_brand ON issues(dataset_id,brand,rank);
        CREATE TABLE IF NOT EXISTS analysis_jobs (
          id TEXT PRIMARY KEY, dataset_id TEXT NOT NULL REFERENCES datasets(id),
          status TEXT NOT NULL, payload TEXT NOT NULL);
        ''')
        if 'metadata' not in [r['name'] for r in db.execute('PRAGMA table_info(datasets)')]:
            db.execute("ALTER TABLE datasets ADD COLUMN metadata TEXT NOT NULL DEFAULT '{}'")
        # Migrate prior snapshots without discarding workflow or complete evidence.
        for ds in db.execute('SELECT id,analysis FROM datasets WHERE analysis IS NOT NULL').fetchall():
            data = json.loads(ds['analysis'])
            if 'issues' in data:
                for issue in data.pop('issues'):
                    save_issue(db, ds['id'], issue)
                db.execute('UPDATE datasets SET analysis=? WHERE id=?', (json.dumps(data),ds['id']))
        for row in db.execute('SELECT * FROM analysis_jobs').fetchall():
            job=json.loads(row['payload'])
            if job['status'] in ('queued','running') and not process_alive(job.get('owner_pid')):
                job.update(status='interrupted',stage='Interrupted by server restart; queued for retry')
                db.execute('UPDATE analysis_jobs SET status=?,payload=? WHERE id=?',('interrupted',json.dumps(job),job['id']))
            JOBS[job['id']]=job


def process_alive(pid):
    if not isinstance(pid,int) or pid<=0:
        return False
    try:
        os.kill(pid,0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def save_issue(db, dataset_id, issue):
    db.execute('INSERT OR REPLACE INTO issues VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
        (dataset_id,issue['id'],issue['rank'],issue['product_id'],issue.get('product_name'),
         issue.get('brand'),issue['aspect'],issue['title'],issue['tier'],issue['priority_score'],
         issue['complaint_count'],issue['baseline_scores']['negative_sentiment'],
         issue['evidence_completeness'],json.dumps(issue,ensure_ascii=False)))


def update_job(jid, **values):
    with LOCK:
        JOBS[jid].update(values)
        job=dict(JOBS[jid])
    with connect() as db:
        db.execute('INSERT OR REPLACE INTO analysis_jobs VALUES(?,?,?,?)',
                   (jid,job['dataset_id'],job['status'],json.dumps(job)))


def validate_records(records):
    if not isinstance(records, list) or not records:
        raise ValueError('Provide at least one feedback record.')
    if len(records) > MAX_ROWS:
        raise ValueError(f'An import supports up to {MAX_ROWS:,} records. Split larger files into datasets.')
    clean, seen, errors = [], set(), []
    for i, item in enumerate(records, 1):
        if not isinstance(item, dict):
            errors.append(f'Row {i}: expected an object.')
            continue
        allowed = {'id','text','product_id','product_name','brand','source','created_at','date',
                   'customer_id','rating','units_sold','revenue_at_risk','attachments','provenance'}
        row = {k:v for k,v in item.items() if k in allowed}
        raw_text = item.get('text') or item.get('review') or item.get('feedback') or ''
        if not isinstance(raw_text,str):
            errors.append(f'Row {i}: text must be a string.')
            continue
        text = raw_text.strip()
        if not text:
            errors.append(f'Row {i}: text is required.')
            continue
        if len(text) > 20000:
            errors.append(f'Row {i}: text exceeds 20,000 characters.')
            continue
        row['id'] = str(row.get('id') or f'row-{i}').strip()[:160]
        if not row['id']:
            errors.append(f'Row {i}: id cannot contain only whitespace.')
            continue
        if row['id'] in seen:
            errors.append(f'Row {i}: duplicate id {row["id"]}.')
            continue
        seen.add(row['id'])
        row['text'] = text
        row['product_id'] = str(row.get('product_id') or '').strip()[:120] or 'unassigned'
        row['product_name'] = str(row.get('product_name') or row['product_id'])[:200]
        row['brand'] = str(row.get('brand') or 'Not supplied')[:160]
        row['source'] = str(row.get('source') or '').strip()[:100] or 'unspecified'
        row['customer_id'] = str(row.get('customer_id') or '')[:160]
        row['created_at'] = str(row.get('created_at') or row.get('date') or '').strip()
        if row['created_at']:
            try:
                datetime.fromisoformat(row['created_at'].replace('Z', '+00:00'))
            except ValueError:
                errors.append(f'Row {i}: created_at must use ISO date format, such as 2026-10-22.')
                continue
        for key in ('rating', 'units_sold', 'revenue_at_risk'):
            val = row.get(key)
            if val not in (None, ''):
                try:
                    val = float(val)
                    if not (0 <= val < 1e15) or (key == 'rating' and not 1 <= val <= 5):
                        raise ValueError()
                    row[key] = val
                except (ValueError, TypeError):
                    errors.append(f'Row {i}: invalid {key}.')
                    break
            else:
                row.pop(key, None)
        else:
            # Redact directly identifiable contact details before local persistence.
            row['text'] = re.sub(r'\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b', '[email redacted]', text, flags=re.I)
            row['text'] = re.sub(r'(?<!\w)(?:\+\d{1,3}[ -]?)?(?:\d[ -]?){10,13}(?!\w)', '[phone redacted]', row['text'])
            if isinstance(row.get('attachments'),str):
                try:
                    row['attachments']=json.loads(row['attachments']) if row['attachments'] else []
                except ValueError:
                    row['attachments']=[]
            if not isinstance(row.get('attachments',[]),list):
                errors.append(f'Row {i}: attachments must be a JSON array.')
                continue
            json.dumps(row,allow_nan=False)
            clean.append(row)
    if errors:
        raise ValueError('Import rejected. ' + ' '.join(errors[:6]) + (f' ({len(errors)} errors total)' if len(errors)>6 else ''))
    return clean


def store_dataset(name, kind, records, dataset_id=None, metadata=None):
    rows = validate_records(records)
    did = dataset_id or uuid.uuid4().hex[:12]
    with connect() as db:
        db.execute('INSERT INTO datasets(id,name,kind,created_at,row_count,metadata) VALUES(?,?,?,?,?,?)', (did,name[:200],kind,now(),len(rows),json.dumps(metadata or {})))
        db.executemany('INSERT INTO feedback VALUES(?,?,?,?,?,?,?,?)', [
            (did,r['id'],r['text'],r['product_id'],r['brand'],r['source'],r['created_at'],json.dumps(r,ensure_ascii=False)) for r in rows])
        db.execute('INSERT INTO audit(dataset_id,action,payload,created_at) VALUES(?,?,?,?)',
                   (did,'dataset_import',json.dumps({'rows':len(rows),'name':name,'kind':kind}),now()))
    return did


def store_jsonl(path, name, kind='public_research', dataset_id=None, metadata=None):
    """Atomic, bounded-memory import used for reproducible corpus acquisition."""
    did=dataset_id or uuid.uuid4().hex[:12]
    count=0
    digest=hashlib.sha256()
    with connect() as db:
        db.execute('INSERT INTO datasets(id,name,kind,created_at,metadata) VALUES(?,?,?,?,?)',
                   (did,name[:200],kind,now(),json.dumps(metadata or {})))
        batch=[]
        def flush():
            nonlocal count
            rows=validate_records(batch)
            db.executemany('INSERT INTO feedback VALUES(?,?,?,?,?,?,?,?)',
                ((did,r['id'],r['text'],r['product_id'],r['brand'],r['source'],r['created_at'],json.dumps(r,ensure_ascii=False)) for r in rows))
            count+=len(rows)
            batch.clear()
        with Path(path).open('rb') as source:
            for line in source:
                digest.update(line)
                if line.strip():
                    batch.append(json.loads(line))
                if len(batch)>=2000:
                    flush()
            if batch:
                flush()
        if not count:
            raise ValueError('The source file contains no reviews.')
        expected=(metadata or {}).get('files',{}).get(Path(path).name,{}).get('sha256')
        if expected and digest.hexdigest()!=expected:
            raise ValueError('Corpus checksum does not match its provenance; import rolled back.')
        expected_count=(metadata or {}).get('retained_rows')
        if expected_count is not None and count!=int(expected_count):
            raise ValueError('Corpus row count does not match its provenance; import rolled back.')
        db.execute('UPDATE datasets SET row_count=? WHERE id=?',(count,did))
        db.execute('INSERT INTO audit(dataset_id,action,payload,created_at) VALUES(?,?,?,?)',
                   (did,'dataset_import',json.dumps({'rows':count,'name':name,'kind':kind,'input_sha256':digest.hexdigest()}),now()))
    return did


def schedule_analysis(dataset_id, config=None):
    # The SQLite claim is atomic across the HTTP service and command-line loader.
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        active=db.execute("SELECT id,payload FROM analysis_jobs WHERE dataset_id=? AND status IN ('queued','running') LIMIT 1",(dataset_id,)).fetchone()
        if active:
            prior=json.loads(active['payload'])
            if process_alive(prior.get('owner_pid')):
                if config is not None:
                    raise ValueError('Analysis is already running. Wait for it to finish before changing weights.')
                return active['id']
            prior.update(status='retried',stage='Worker exited; replaced by a new job')
            db.execute('UPDATE analysis_jobs SET status=?,payload=? WHERE id=?',('retried',json.dumps(prior),active['id']))
        jid=uuid.uuid4().hex
        job={'id':jid,'dataset_id':dataset_id,'status':'queued','started_at':now(),
             'stage':'Waiting for analysis worker','processed':0,'total':0,'config':config,'owner_pid':os.getpid()}
        db.execute('INSERT INTO analysis_jobs VALUES(?,?,?,?)',(jid,dataset_id,'queued',json.dumps(job)))
    with LOCK:
        JOBS[jid]=job
    POOL.submit(run_analysis,jid,dataset_id,config)
    return jid


def run_analysis(jid,dataset_id,config):
    started=time.perf_counter()
    lockfile=None
    try:
        lockfile=open(str(DB_PATH)+'.analysis.lock','a')
        fcntl.flock(lockfile,fcntl.LOCK_EX)
        started=time.perf_counter()
        from engine.pipeline import analyze
        update_job(jid,status='running',stage='Reading reviews')
        with connect() as db:
            ds=db.execute('SELECT * FROM datasets WHERE id=?',(dataset_id,)).fetchone()
            if not ds:
                raise ValueError('Dataset not found')
            records=[json.loads(r['payload']) for r in db.execute('SELECT payload FROM feedback WHERE dataset_id=? ORDER BY rowid',(dataset_id,))]
        effective=dict(config if config is not None else json.loads(ds['config']))
        effective['include_records']=False
        effective['evidence_limit']=None  # Application evidence exports must remain complete.
        update_job(jid,total=len(records))
        result=analyze(records,effective,progress_callback=lambda progress:update_job(jid,**progress))
        # Raw records live in paginated SQLite, rather than every dashboard response.
        result.pop('records',None)
        result['engine_seconds']=round(time.perf_counter()-started,4)
        result['analyzed_at']=now()
        update_job(jid,stage='Saving issues and complete evidence',processed=len(records))
        with connect() as db:
            db.execute('DELETE FROM issue_evidence WHERE dataset_id=?',(dataset_id,))
            db.execute('DELETE FROM issues WHERE dataset_id=?',(dataset_id,))
            for issue in result.pop('issues',[]):
                evidence=issue.get('evidence',[])
                db.executemany('INSERT INTO issue_evidence VALUES(?,?,?,?,?)',
                               ((dataset_id,issue['id'],n,e['record_id'],json.dumps(e,ensure_ascii=False)) for n,e in enumerate(evidence)))
                issue['evidence_count']=len(evidence)
                issue['evidence']=evidence[:8]
                save_issue(db,dataset_id,issue)
            result['analysis_seconds']=round(time.perf_counter()-started,4)
            db.execute('UPDATE datasets SET analysis=?,config=?,analyzed_version=?,error=NULL WHERE id=?',
                       (json.dumps(result,ensure_ascii=False),json.dumps(result.get('config',config or {})),ds['version'],dataset_id))
        update_job(jid,status='complete',stage='Analysis complete',completed_at=now(),seconds=round(time.perf_counter()-started,4),processed=len(records))
    except Exception as exc:
        with connect() as db:
            db.execute('UPDATE datasets SET error=? WHERE id=?',(str(exc),dataset_id))
        update_job(jid,status='failed',error=str(exc),stage='Analysis failed')
        import traceback
        traceback.print_exc()
    finally:
        if lockfile is not None:
            fcntl.flock(lockfile,fcntl.LOCK_UN)
            lockfile.close()


def seed_available():
    with connect() as db:
        ids={r[0] for r in db.execute('SELECT id FROM datasets')}
    corpus=ROOT/'data/public/amazon_100k/normalized_reviews.jsonl'
    provenance=corpus.parent/'provenance.json'
    if corpus.exists() and provenance.exists() and 'amazon-100k' not in ids:
        store_jsonl(corpus,'Amazon Electronics · 100,000+ real reviews','public_research',
                    'amazon-100k',json.loads(provenance.read_text()))
        schedule_analysis('amazon-100k')
    demo=ROOT/'data/demo/enterprise_feedback.csv'
    if not demo.exists():
        candidates=list((ROOT/'data/demo').glob('*.csv')) if (ROOT/'data/demo').exists() else []
        if candidates:
            demo=candidates[0]
    if demo.exists() and 'demo' not in ids:
        with demo.open(newline='') as f:
            store_dataset('Enterprise laptop scenario','synthetic',list(csv.DictReader(f)),'demo')
        schedule_analysis('demo')
    test=ROOT/'data/public/semeval2014/test.jsonl'
    if test.exists() and 'public-laptop' not in ids:
        rows=[]
        for i,line in enumerate(test.read_text().splitlines()):
            r=json.loads(line)
            rows.append({'id':f'semeval-{r.get("sentence_id",r.get("id",i))}','text':r['text'],'product_id':'unassigned',
                         'product_name':'Laptop review corpus','brand':'Not available in source',
                         'source':'SemEval 2014','provenance':'Public research data; products and dates unavailable'})
        store_dataset('SemEval laptop reviews','public_research',rows,'public-laptop')
        schedule_analysis('public-laptop')
    with connect() as db:
        pending=[r['id'] for r in db.execute('SELECT id FROM datasets WHERE analysis IS NULL AND error IS NULL')]
        # Re-analyze older engine snapshots after a software upgrade.
        for r in db.execute('SELECT id,analysis FROM datasets WHERE analysis IS NOT NULL'):
            prior=json.loads(r['analysis'])
            if prior.get('config',{}).get('engine_version')!='2.0.0':
                pending.append(r['id'])
        pending.extend(r[0] for r in db.execute("SELECT DISTINCT dataset_id FROM analysis_jobs WHERE status='interrupted'"))
    for did in set(pending):
        with LOCK:
            interrupted=[j for j in JOBS.values() if j['dataset_id']==did and j['status']=='interrupted']
        with connect() as db:
            active=db.execute("SELECT payload FROM analysis_jobs WHERE dataset_id=? AND status IN ('queued','running')",(did,)).fetchone()
        if not (active and process_alive(json.loads(active['payload']).get('owner_pid'))):
            schedule_analysis(did,interrupted[-1].get('config') if interrupted else None)
        for job in interrupted:
            update_job(job['id'],status='retried',stage='Retried in a new analysis job')


def issue_page(dataset_id, offset=0, limit=30, query='', tier='', brand='', status='', sort='priority', issue_id='', db=None):
    conditions=['i.dataset_id=?']; args=[dataset_id]
    for column,value in [('tier',tier),('brand',brand),('id',issue_id)]:
        if value:
            conditions.append(f'i.{column}=?'); args.append(value)
    if status:
        conditions.append("COALESCE(w.status,'open')=?"); args.append(status)
    if query:
        conditions.append("(i.title||' '||i.product_name||' '||i.product_id||' '||i.brand) LIKE ? ESCAPE '\\'")
        args.append('%'+query[:500].replace('\\','\\\\').replace('%','\\%').replace('_','\\_')+'%')
    where=' AND '.join(conditions)
    join=' FROM issues i LEFT JOIN workflow w ON w.dataset_id=i.dataset_id AND w.issue_id=i.id WHERE '+where
    order={'priority':'i.rank','frequency':'i.complaints DESC,i.rank','negative':'i.negative_ratio DESC,i.complaints DESC,i.rank'}.get(sort,'i.rank')
    with (nullcontext(db) if db is not None else connect()) as db:
        total=db.execute('SELECT count(*)'+join,args).fetchone()[0]
        rows=db.execute("SELECT i.payload,w.status,w.owner,w.note,w.due_date,w.updated_at"+join+' ORDER BY '+order+' LIMIT ? OFFSET ?',args+[limit,offset]).fetchall()
    items=[]
    for row in rows:
        item=json.loads(row['payload'])
        item['workflow']={k:row[k] or ('open' if k=='status' else '') for k in ('status','owner','note','due_date','updated_at')}
        items.append(item)
    return {'items':items,'total':total,'offset':offset,'limit':limit}


def dataset_analysis(dataset_id, full=False, db=None):
    connection=db
    with (nullcontext(connection) if connection is not None else connect()) as db:
        ds=db.execute('SELECT * FROM datasets WHERE id=?',(dataset_id,)).fetchone()
        if not ds:
            raise KeyError('Dataset not found')
        result=json.loads(ds['analysis']) if ds['analysis'] else {'summary':{},'warnings':[]}
        tiers={r[0]:r[1] for r in db.execute('SELECT tier,count(*) FROM issues WHERE dataset_id=? GROUP BY tier',(dataset_id,))}
        statuses={r[0]:r[1] for r in db.execute("SELECT COALESCE(w.status,'open'),count(*) FROM issues i LEFT JOIN workflow w ON i.dataset_id=w.dataset_id AND i.id=w.issue_id WHERE i.dataset_id=? GROUP BY COALESCE(w.status,'open')",(dataset_id,))}
        brands=[r[0] for r in db.execute('SELECT DISTINCT brand FROM issues WHERE dataset_id=? ORDER BY brand',(dataset_id,))]
        completeness=db.execute('SELECT avg(completeness) FROM issues WHERE dataset_id=?',(dataset_id,)).fetchone()[0] or 0
        aspects=[{'name':r[0],'count':r[1]} for r in db.execute('SELECT aspect,sum(complaints) FROM issues WHERE dataset_id=? GROUP BY aspect ORDER BY sum(complaints) DESC LIMIT 12',(dataset_id,))]
        monthly=[{'month':r[0],'count':r[1]} for r in db.execute("SELECT substr(created_at,1,7),count(*) FROM feedback WHERE dataset_id=? AND created_at<>'' GROUP BY substr(created_at,1,7) ORDER BY 1",(dataset_id,))]
    page=issue_page(dataset_id,limit=1000000 if full else 20,db=connection)
    result['issues']=page['items']
    result['issues_total']=page['total']
    result['overview']={'issue_count':page['total'],'tier_counts':tiers,'workflow_counts':statuses,'brands':brands,
                        'mean_evidence_completeness':completeness,'top_aspects':aspects,'monthly_reviews':monthly,
                        'product_count':result.get('summary',{}).get('product_count',0)}
    result['pipeline']=result.get('config',{})
    result['dataset']={k:ds[k] for k in ['id','name','kind','created_at','row_count','version','analyzed_version','error']}
    result['dataset']['metadata']=json.loads(ds['metadata'])
    with (nullcontext(connection) if connection is not None else connect()) as db:
        job=db.execute("SELECT payload FROM analysis_jobs WHERE dataset_id=? AND status IN ('queued','running') ORDER BY rowid DESC LIMIT 1",(dataset_id,)).fetchone()
    result['job']=json.loads(job['payload']) if job else None
    return result


def iter_issues(dataset_id, brand='', db=None):
    """One issue at a time for complete exports without a corpus-sized heap."""
    sql="SELECT i.payload,w.status,w.owner,w.note,w.due_date,w.updated_at FROM issues i LEFT JOIN workflow w ON w.dataset_id=i.dataset_id AND w.issue_id=i.id WHERE i.dataset_id=?"
    args=[dataset_id]
    if brand:
        sql+=' AND i.brand=?'; args.append(brand)
    with (nullcontext(db) if db is not None else connect()) as db:
        for row in db.execute(sql+' ORDER BY i.rank',args):
            item=json.loads(row['payload'])
            item['workflow']={k:row[k] or ('open' if k=='status' else '') for k in ('status','owner','note','due_date','updated_at')}
            yield item


def safe_csv(value):
    value=str(value if value is not None else '')
    risky=value.lstrip(' \t\r\n')[:1]
    return "'"+value if value and (value[0] in '\t\r\n' or (risky and risky in '=+-@')) else value


class Handler(BaseHTTPRequestHandler):
    server_version='SignalDesk/2.0'

    def log_message(self, fmt, *args):
        if not args or '/api/jobs/' not in str(args[0]):
            sys.stderr.write('%s %s\n' % (self.log_date_time_string(),fmt%args))

    def reply(self,data,status=200,ctype='application/json; charset=utf-8',filename=None):
        if isinstance(data,(dict,list)):
            data=json.dumps(data,ensure_ascii=False,allow_nan=False)
        if isinstance(data,str):
            data=data.encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type',ctype)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Frame-Options','DENY')
        if filename:
            self.send_header('Content-Disposition',f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(data)

    def stream_file(self,file,ctype,filename):
        file.flush(); size=file.buffer.tell(); file.buffer.seek(0)
        self.send_response(200)
        self.send_header('Content-Type',ctype)
        self.send_header('Content-Length',str(size))
        self.send_header('Content-Disposition',f'attachment; filename="{filename}"')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Cache-Control','no-store'); self.end_headers()
        for chunk in iter(lambda:file.buffer.read(64*1024),b''):
            self.wfile.write(chunk)

    def do_GET(self):
        try:
            if not self.local_host():
                return self.reply({'error':'Only a local Host is allowed.'},403)
            self.get()
        except KeyError as exc:
            self.reply({'error':str(exc)},404)
        except (ValueError,TypeError) as exc:
            self.reply({'error':str(exc)},400)
        except Exception as exc:
            import traceback
            traceback.print_exc()
            self.reply({'error':'The operation failed. See the local server log.'},500)

    def get(self):
        parsed=urlparse(self.path)
        path=unquote(parsed.path)
        qs={k:v[0] for k,v in parse_qs(parsed.query).items()}
        did=qs.get('dataset','amazon-100k')
        if path=='/api/health':
            return self.reply({'status':'ok','version':'2.0.0','mode':'local','max_import_rows':MAX_ROWS,'max_import_bytes':MAX_BYTES})
        if path=='/api/datasets':
            with connect() as db:
                rows=[dict(r) for r in db.execute('SELECT id,name,kind,created_at,row_count,analyzed_version,error FROM datasets ORDER BY row_count DESC')]
            return self.reply(rows)
        if path=='/api/dashboard':
            return self.reply(dataset_analysis(did))
        if path in ('/api/issues','/api/issue'):
            page=issue_page(did,offset=max(0,int(qs.get('offset',0))),limit=max(1,min(100,int(qs.get('limit',30)))),
                            query=qs.get('q',''),tier=qs.get('tier',''),brand=qs.get('brand',''),status=qs.get('status',''),
                            sort=qs.get('sort','priority'),issue_id=qs.get('id',''))
            if path=='/api/issue':
                if not qs.get('id') or not page['items']:
                    raise KeyError('Issue not found')
                return self.reply(page['items'][0])
            return self.reply(page)
        if path=='/api/records':
            limit=max(1,min(int(qs.get('limit',30)),100))
            offset=max(0,int(qs.get('offset',0)))
            query=qs.get('q','')[:500]
            with connect() as db:
                cond='dataset_id=?'; args=[did]
                if query:
                    cond+=' AND text LIKE ? ESCAPE \'\\\''
                    args.append('%'+query.replace('\\','\\\\').replace('%','\\%').replace('_','\\_')+'%')
                total=db.execute('SELECT count(*) FROM feedback WHERE '+cond,args).fetchone()[0]
                rows=[json.loads(r['payload']) for r in db.execute('SELECT payload FROM feedback WHERE '+cond+' ORDER BY rowid LIMIT ? OFFSET ?',args+[limit,offset])]
            return self.reply({'records':rows,'total':total,'offset':offset,'limit':limit})
        if path=='/api/evidence':
            limit=max(1,min(int(qs.get('limit',8)),100))
            offset=max(0,int(qs.get('offset',0)))
            iid=qs.get('issue','')
            with connect() as db:
                total=db.execute('SELECT count(*) FROM issue_evidence WHERE dataset_id=? AND issue_id=?',(did,iid)).fetchone()[0]
                rows=[json.loads(r['payload']) for r in db.execute('SELECT payload FROM issue_evidence WHERE dataset_id=? AND issue_id=? ORDER BY position LIMIT ? OFFSET ?',(did,iid,limit,offset))]
            return self.reply({'records':rows,'total':total,'offset':offset,'limit':limit})
        if path=='/api/audit':
            with connect() as db:
                rows=[dict(r) for r in db.execute('SELECT * FROM audit WHERE dataset_id=? ORDER BY id DESC LIMIT 100',(did,))]
            return self.reply(rows)
        if path.startswith('/api/jobs/'):
            with connect() as db:
                row=db.execute('SELECT payload FROM analysis_jobs WHERE id=?',(path.rsplit('/',1)[-1],)).fetchone()
            if not row:
                raise KeyError('Job not found')
            return self.reply(json.loads(row['payload']))
        if path=='/api/evaluation':
            files={}
            for p in (ROOT/'artifacts').glob('*.json'):
                if any(k in p.name for k in ('metrics','evaluation','benchmark','sensitivity','scale_check')) and p.stat().st_size<3_000_000:
                    try:
                        files[p.name]=json.loads(p.read_text())
                    except (ValueError,OSError):
                        pass
            return self.reply(files)
        if path=='/api/export':
            if qs.get('format')=='reviews':
                # Disk spool keeps large raw exports out of the response heap.
                import tempfile
                with tempfile.TemporaryFile(mode='w+',encoding='utf-8',newline='') as tmp:
                    writer=csv.writer(tmp)
                    fields=['id','product_id','product_name','brand','created_at','rating','source','text']
                    writer.writerow(fields)
                    with connect() as db:
                        brand=qs.get('brand','')
                        sql='SELECT payload FROM feedback WHERE dataset_id=?'+(' AND brand=?' if brand else '')+' ORDER BY rowid'
                        args=(did,brand) if brand else (did,)
                        for row in db.execute(sql,args):
                            r=json.loads(row['payload']); writer.writerow([safe_csv(r.get(k,'')) for k in fields])
                    self.stream_file(tmp,'text/csv; charset=utf-8','signaldesk-source-reviews.csv')
                return
            with connect() as export_db:
                export_db.execute('BEGIN')
                import tempfile
                data=dataset_analysis(did,db=export_db)
                brand=qs.get('brand','')
                issues=iter_issues(did,brand,db=export_db)
                fmt=qs.get('format','json')
                if fmt=='csv':
                    with tempfile.TemporaryFile(mode='w+',encoding='utf-8',newline='') as tmp:
                        writer=csv.writer(tmp)
                        writer.writerow(['rank','product','brand','issue','score','priority','complaints','evidence_completeness','status','owner','due_date'])
                        for i in issues:
                            writer.writerow([safe_csv(x) for x in [i.get('rank'),i.get('product_name',i.get('product_id')),i.get('brand'),i.get('title',i.get('aspect')),i.get('priority_score'),i.get('tier'),i.get('complaint_count'),i.get('evidence_completeness'),i['workflow']['status'],i['workflow'].get('owner'),i['workflow'].get('due_date')]])
                        self.stream_file(tmp,'text/csv; charset=utf-8','signaldesk-issues.csv')
                    return
                if fmt=='html':
                    return self.reply(report_html(data,issues,brand),ctype='text/html; charset=utf-8',filename='signaldesk-brand-report.html')
                data.pop('issues',None)
                data['export_scope']={'brand_filter':brand or None,'exported_issue_count':issue_page(did,brand=brand,limit=1,db=export_db)['total'],'summary_scope':'Full dataset; not filtered by brand'}
                # Stream every issue and every evidence row into a disk spool. No
                # complete issue list or full corpus JSON string is materialized.
                with tempfile.TemporaryFile(mode='w+',encoding='utf-8',newline='') as tmp:
                    prefix=json.dumps(data,ensure_ascii=False,allow_nan=False)
                    tmp.write(prefix[:-1]+',"issues":[')
                    first=True
                    for issue in issues:
                        if not first: tmp.write(',')
                        first=False
                        issue.pop('evidence',None)
                        tmp.write(json.dumps(issue,ensure_ascii=False,allow_nan=False)[:-1]+',"evidence":[')
                        first_evidence=True
                        for row in export_db.execute('SELECT payload FROM issue_evidence WHERE dataset_id=? AND issue_id=? ORDER BY position',(did,issue['id'])):
                            if not first_evidence: tmp.write(',')
                            first_evidence=False; tmp.write(row['payload'])
                        tmp.write(']}')
                    tmp.write(']}')
                    self.stream_file(tmp,'application/json; charset=utf-8','signaldesk-evidence-report.json')
                return
        if path=='/api/template':
            template='id,text,product_id,product_name,brand,source,created_at,customer_id,rating\nT001,"The battery drains in an hour.",LAP-01,Laptop Model A,Example Brand,support_ticket,2026-10-22,C001,1\n'
            return self.reply(template,ctype='text/csv; charset=utf-8',filename='feedback-template.csv')
        if path.startswith('/api/'):
            raise KeyError('Endpoint not found')
        file=(STATIC/(path.lstrip('/') or 'index.html')).resolve()
        if not file.is_relative_to(STATIC.resolve()) or not file.is_file():
            raise KeyError('File not found')
        ctype={'.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8','.js':'text/javascript; charset=utf-8','.svg':'image/svg+xml'}.get(file.suffix,'application/octet-stream')
        return self.reply(file.read_bytes(),ctype=ctype)

    def do_POST(self):
        try:
            if not self.local_host():
                return self.reply({'error':'Only a local Host is allowed.'},403)
            origin=self.headers.get('Origin')
            if origin and origin!=f'http://{self.headers.get("Host")}':
                return self.reply({'error':'Cross-origin changes are not allowed.'},403)
            size=int(self.headers.get('Content-Length',0))
            if size<0:
                raise ValueError('Invalid Content-Length.')
            if size>MAX_BYTES:
                return self.reply({'error':'File exceeds the 128 MB limit. Use scripts/load_corpus.py for larger JSONL files.'},413)
            body=self.rfile.read(size)
            def reject_constant(value):
                raise ValueError(f'Invalid JSON constant: {value}')
            payload=json.loads(body,parse_constant=reject_constant) if body else {}
            if not isinstance(payload,dict):
                raise ValueError('Request body must be a JSON object.')
            self.post(urlparse(self.path).path,payload)
        except KeyError as exc:
            self.reply({'error':str(exc)},404)
        except (ValueError,TypeError) as exc:
            self.reply({'error':str(exc)},400)
        except Exception as exc:
            import traceback
            traceback.print_exc()
            self.reply({'error':'The operation failed. See the local server log.'},500)

    def post(self,path,payload):
        if path=='/api/import':
            records=payload.get('records')
            if 'csv' in payload:
                if not isinstance(payload['csv'],str):
                    raise ValueError('csv must contain text.')
                raw=payload['csv'].lstrip('\ufeff')
                records=list(csv.DictReader(io.StringIO(raw)))
            did=store_dataset(str(payload.get('name') or 'Imported enterprise feedback'),'imported',records)
            jid=schedule_analysis(did)
            return self.reply({'dataset_id':did,'job_id':jid},201)
        if path=='/api/analyze':
            did=str(payload.get('dataset_id','amazon-100k'))
            with connect() as db:
                if not db.execute('SELECT 1 FROM datasets WHERE id=?',(did,)).fetchone():
                    raise KeyError('Dataset not found')
            config=payload.get('config')
            if config is not None and not isinstance(config,dict):
                raise ValueError('Config must be an object.')
            if config and 'weights' in config:
                weights=config['weights']
                if not isinstance(weights,dict) or not weights or any(not isinstance(v,(int,float)) or not 0<=v<=100 for v in weights.values()) or sum(weights.values())==0:
                    raise ValueError('Weights must be finite, nonnegative, and have a positive total.')
            return self.reply({'job_id':schedule_analysis(did,config)},202)
        if path=='/api/workflow':
            did=str(payload.get('dataset_id','amazon-100k')); iid=str(payload.get('issue_id',''))
            if not issue_page(did,issue_id=iid,limit=1)['items']:
                raise KeyError('Issue not found in this dataset.')
            status=payload.get('status','open')
            if status not in ('open','reviewing','assigned','resolved','dismissed'):
                raise ValueError('Invalid workflow status.')
            owner=str(payload.get('owner',''))[:160]; note=str(payload.get('note',''))[:3000]
            due=str(payload.get('due_date',''))[:10]
            if due:
                datetime.strptime(due,'%Y-%m-%d')
            with connect() as db:
                db.execute('INSERT INTO workflow VALUES(?,?,?,?,?,?,?) ON CONFLICT(dataset_id,issue_id) DO UPDATE SET status=excluded.status,owner=excluded.owner,note=excluded.note,due_date=excluded.due_date,updated_at=excluded.updated_at',
                           (did,iid,status,owner,note,due,now()))
                db.execute('INSERT INTO audit(dataset_id,issue_id,action,payload,created_at) VALUES(?,?,?,?,?)',
                           (did,iid,'workflow_update',json.dumps({'status':status,'owner':owner,'note':note,'due_date':due}),now()))
            return self.reply({'saved':True})
        raise KeyError('Endpoint not found')

    def local_host(self):
        host=self.headers.get('Host','').lower()
        port=self.server.server_address[1]
        return host in (f'127.0.0.1:{port}',f'localhost:{port}')


def report_html(data,issues,brand):
    esc=lambda x:html.escape(str(x if x is not None else ''))
    parts=['<!doctype html><html><head><meta charset="utf-8"><title>SignalDesk Brand Action Report</title><style>body{font:15px/1.6 Arial,sans-serif;color:#172b31;max-width:960px;margin:50px auto;padding:0 28px}h1{font-size:30px}h2{font-size:20px;margin-top:30px}table{width:100%;border-collapse:collapse}td,th{text-align:left;border:1px solid #ddd;padding:9px}th{background:#edf3f2}blockquote{border-left:3px solid #628b84;margin-left:0;padding-left:18px}small{color:#5d6b70}.notice{background:#f5f5eb;padding:15px}@media print{body{margin:0}section{break-inside:avoid}}</style></head><body>']
    parts.append(f'<h1>Brand action report{": "+esc(brand) if brand else ""}</h1><p>Generated {esc(now())}. Dataset: {esc(data["dataset"]["name"])}.</p>')
    parts.append('<p class="notice">Decision support for human review. Scores use a transparent policy rubric. Evidence completeness is a heuristic, not a probability that a complaint is true. No brand notification or delisting has been performed.</p>')
    if data['dataset']['kind']=='synthetic':
        parts.append('<p><strong>All records, brands, and operational metadata in this report are fictional demonstration data.</strong></p>')
    elif data['dataset']['kind']=='public_research' and not data['dataset'].get('metadata'):
        parts.append('<p><strong>Public research corpus. Individual product, brand, sales and date metadata are unavailable. Findings are pooled research examples.</strong></p>')
    for i in issues:
        parts.append(f'<section><h2>{esc(i.get("rank"))}. {esc(i.get("title",i.get("aspect")))}</h2><p>{esc(i.get("product_name",i.get("product_id")))} / {esc(i.get("brand"))} · {esc(i.get("tier"))} · Score {esc(i.get("priority_score"))}/100</p>')
        explanation=i.get('explanation',[])
        if not isinstance(explanation,list):
            explanation=[explanation]
        parts.extend(f'<p>{esc(line)}</p>' for line in explanation)
        parts.append(f'<p><strong>Recommended next step:</strong> {esc(i.get("recommended_action","Review evidence and assign an owner."))}</p>')
        parts.append('<table><tr><th>Factor</th><th>Normalized value</th><th>Weight</th><th>Points</th></tr>')
        for name,f in i.get('factors',{}).items():
            parts.append(f'<tr><td>{esc(name)}</td><td>{float(f.get("value",0)):.3f}</td><td>{float(f.get("weight",0)):.3f}</td><td>{float(f.get("contribution",0)):.2f}</td></tr>')
        parts.append('</table>')
        if i.get('safety_override'):
            parts.append('<p><strong>Safety escalation:</strong> A configured safety floor raises this issue for immediate human assessment.</p>')
        for e in i.get('evidence',[])[:5]:
            parts.append(f'<blockquote>{esc(e.get("text"))}<br><small>{esc(e.get("record_id"))} · {esc(e.get("source"))}</small></blockquote>')
        w=i['workflow']; parts.append(f'<p><strong>Action:</strong> {esc(w["status"])}. Owner: {esc(w.get("owner")) or "Unassigned"}. Due: {esc(w.get("due_date")) or "Not set"}.<br>{esc(w.get("note"))}</p></section>')
    parts.append('<hr><small>SignalDesk · Harsha A · 22MID0111. Correlation in feedback does not establish root cause. Source data and evaluation limitations accompany the project.</small></body></html>')
    return ''.join(parts)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--no-seed',action='store_true')
    args=parser.parse_args()
    initialize()
    if not args.no_seed:
        seed_available()
    server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
    print(f'SignalDesk running at http://127.0.0.1:{args.port}',flush=True)
    print(f'Local SQLite database: {DB_PATH}',flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        POOL.shutdown(wait=False,cancel_futures=True)


if __name__=='__main__':
    main()
