"""Verify and extract the public-only analysis snapshot in the deployment image."""
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
folder=Path('deployment/snapshot')
manifest=json.loads((folder/'manifest.json').read_text())
with tempfile.TemporaryFile() as combined:
    for part in manifest['parts']:
        path=folder/part['name']
        raw=path.read_bytes()
        assert len(raw)==part['bytes'] and hashlib.sha256(raw).hexdigest()==part['sha256']
        combined.write(raw)
    combined.seek(0)
    with gzip.GzipFile(fileobj=combined) as source,Path('deployment/public.sqlite3').open('wb') as target:shutil.copyfileobj(source,target)
hash_value=hashlib.sha256()
with Path('deployment/public.sqlite3').open('rb') as source:
    for chunk in iter(lambda:source.read(1024*1024),b''):hash_value.update(chunk)
assert hash_value.hexdigest()==manifest['database_sha256']
print('Public snapshot checksum verified')
