"""Create a portable local-use Review II bundle without machine-specific state."""
from pathlib import Path
import hashlib
import json
from datetime import datetime, timezone
import zipfile

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'deliverables'/'SignalDesk_Review_II_Complete.zip'

def include(p):
    relative=p.relative_to(ROOT)
    if not p.is_file() or any(part in ('__pycache__','.pytest_cache') for part in relative.parts):
        return False
    if p.suffix in ('.pyc','.rar','.zip') or '.sqlite3' in p.name:
        return False
    if 'superseded' in p.name or p.name == 'bundle_verification.json':
        return False
    if 'amazon_100k' in relative.parts:
        return p.name in {'normalized_reviews.jsonl','products.jsonl','provenance.json','README.md'}
    if relative.parts[0]=='artifacts':
        build_sources={'build_deck.mjs','finalize_deck.mjs','deck_results.json','report_results.json','speaker_notes.json','deliverables-qa.json','presentation-validation-v6.json'}
        return len(relative.parts)==2 or (relative.parts[1]=='screenshots' and 'v2' in p.name and 'iab' not in p.name) or (relative.parts[1]=='build' and p.name in build_sources)
    # Amazon sample retained locally; its text is not necessary for any delivered
    # experiment. Include provenance only in the portable bundle.
    if 'amazon_electronics_sample' in relative.parts and p.suffix=='.jsonl':
        return False
    return True

def main():
    sources=[ROOT/name for name in ('README.md','USER_MANUAL.md','USER_MANUAL.html','run.sh','Start_Project.command','Setup_Project.command','requirements.txt','.gitignore')]
    for folder in ('app','engine','scripts','tests','research','data/demo','data/public','artifacts','deliverables'):
        sources.extend(p for p in (ROOT/folder).rglob('*') if include(p))
    sources=sorted(set(sources))
    files=[{'path':str(p.relative_to(ROOT)), 'bytes':p.stat().st_size, 'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sources]
    manifest={'project':'SignalDesk Review II','created_at_utc':datetime.now(timezone.utc).isoformat(),
              'purpose':'Local research and demonstration bundle. Upstream datasets retain their own terms.',
              'excluded':'Virtual environments, live SQLite state and backups, supplied original documents, temporary renders, source archive prefixes, raw source identifiers and superseded runs. Normalized100500-review corpus is included for local academic use.',
              'files':files}
    OUT.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(OUT,'w',zipfile.ZIP_DEFLATED,compresslevel=8) as z:
        for p in sources:
            z.write(p,'SignalDesk/'+str(p.relative_to(ROOT)))
        z.writestr('SignalDesk/BUNDLE_MANIFEST.json',json.dumps(manifest,indent=2))
    with zipfile.ZipFile(OUT) as z:
        assert z.testzip() is None
        assert 'SignalDesk/app/server.py' in z.namelist()
        assert 'SignalDesk/deliverables/Review_II_Presentation.pptx' in z.namelist()
    print(json.dumps({'archive':str(OUT),'files':len(files),'bytes':OUT.stat().st_size,'sha256':hashlib.sha256(OUT.read_bytes()).hexdigest()},indent=2))

if __name__=='__main__':
    main()
