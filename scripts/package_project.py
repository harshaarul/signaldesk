"""Create a portable SignalDesk distribution without local state or personal branding."""
from pathlib import Path
import hashlib
import json
from datetime import datetime, timezone
import zipfile

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'deliverables/SignalDesk_Complete.zip'
RETIRED={'README_DELIVERABLES.md','build_report.py','export_speaker_notes.py','patch_pptx_equation.py','prepare_deliverable_results.py'}
ROOT_FILES=('README.md','USER_MANUAL.md','USER_MANUAL.html','DEPLOYMENT.md','run.sh','Open_SignalDesk.command','Train_Project.command','Start_Project.command','Setup_Project.command','requirements.txt','.gitignore','.gitattributes','Dockerfile','.dockerignore','render.yaml')

def include(p):
    r=p.relative_to(ROOT)
    if not p.is_file() or any(x in ('__pycache__','.pytest_cache','node_modules','training_runs') for x in r.parts):return False
    if r.parts[:2]==('deployment','snapshot'):return p.name=='manifest.json' or p.name.startswith('public.part')
    if p.name in RETIRED or p.suffix in ('.pyc','.rar','.zip') or '.sqlite3' in p.name:return False
    if r.parts[0]=='artifacts':
        return len(r.parts)==2 and 'superseded' not in p.name and p.name not in {'bundle_verification.json','github-files.txt'}
    if r.parts[0]=='deliverables':
        return p.name in {'SignalDesk_Quick_Guide.pdf','Sample_Brand_Action_Report.html','Sample_Evidence_Bundle.json','Sample_Priority_Table.csv'}
    if 'amazon_100k' in r.parts:return p.name in {'normalized_reviews.jsonl','normalized_reviews.jsonl.gz','products.jsonl','provenance.json','README.md'}
    if 'amazon_electronics_sample' in r.parts and p.suffix=='.jsonl':return False
    return True

def main():
    sources=[ROOT/p for p in ROOT_FILES]
    for folder in ('app','engine','scripts','tests','research','docs','deployment','data/demo','data/public','artifacts','deliverables'):
        sources.extend(p for p in (ROOT/folder).rglob('*') if include(p))
    sources=sorted(set(sources))
    files=[{'path':str(p.relative_to(ROOT)),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sources]
    manifest={'project':'SignalDesk','created_at_utc':datetime.now(timezone.utc).isoformat(),'purpose':'Local research use; upstream data retain their own attribution and terms.','excluded':'Virtual environments, live databases, private uploads, raw downloads, training candidates and retired academic presentation material.','files':files}
    OUT.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(OUT,'w',zipfile.ZIP_DEFLATED,compresslevel=8) as z:
        for p in sources:z.write(p,'SignalDesk/'+str(p.relative_to(ROOT)))
        z.writestr('SignalDesk/BUNDLE_MANIFEST.json',json.dumps(manifest,indent=2))
    with zipfile.ZipFile(OUT) as z:
        assert z.testzip() is None
        assert 'SignalDesk/USER_MANUAL.html' in z.namelist()
        assert 'SignalDesk/deliverables/SignalDesk_Quick_Guide.pdf' in z.namelist()
    print(json.dumps({'archive':str(OUT),'files':len(files),'bytes':OUT.stat().st_size,'sha256':hashlib.sha256(OUT.read_bytes()).hexdigest()},indent=2))

if __name__=='__main__':main()
