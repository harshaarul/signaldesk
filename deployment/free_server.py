"""Run the unchanged analysis engine with explicit free-host limits and public seed data."""
from pathlib import Path
import shutil
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app import server

server.DB_PATH.parent.mkdir(parents=True,exist_ok=True)
if not server.DB_PATH.exists():shutil.copyfile(ROOT/'deployment/public.sqlite3',server.DB_PATH)
server.MAX_ROWS=5000
server.MAX_BYTES=5*1024*1024

class FreeHandler(server.Handler):
    def get(self):
        path=self.path.split('?',1)[0]
        if path in ('/','/index.html'):
            page=(server.STATIC/'index.html').read_text()
            banner='<div role="note" style="padding:14px 18px;margin-bottom:18px;background:#fff6df;border:1px solid #e4ca8a;border-radius:9px;color:#624b18">Free hosted workspace: saved changes can reset after a restart. Download reports to keep your work. Uploads: 5,000 rows / 5 MB. Full-corpus reanalysis is available in the laptop application.</div>'
            return self.reply(page.replace('<div class="dataset-bar">',banner+'<div class="dataset-bar">'),ctype='text/html; charset=utf-8')
        if path=='/api/health':
            return self.reply({'status':'ok','version':'2.0.0','mode':'free-hosted','max_import_rows':server.MAX_ROWS,'max_import_bytes':server.MAX_BYTES,'storage':'temporary; changes may reset after a service restart'})
        return super().get()

    def post(self,path,payload):
        if path=='/api/analyze':
            did=str(payload.get('dataset_id','amazon-100k'))
            with server.connect() as db:row=db.execute('SELECT row_count FROM datasets WHERE id=?',(did,)).fetchone()
            if row and row[0]>server.MAX_ROWS:
                return self.reply({'error':'Full-corpus reanalysis exceeds the free host limit. Use the complete laptop application. Existing results and evidence remain available.'},400)
        return super().post(path,payload)


def resume_small_imports():
    with server.connect() as db:pending=[r[0] for r in db.execute('SELECT id FROM datasets WHERE row_count<=? AND analysis IS NULL AND error IS NULL',(server.MAX_ROWS,))]
    for did in pending:server.schedule_analysis(did)

server.Handler=FreeHandler
server.seed_available=resume_small_imports
server.main()
