"""Extract and verify the deployment corpus against publisher acquisition provenance."""
import gzip
import hashlib
import json
from pathlib import Path
import shutil
folder=Path('data/public/amazon_100k')
with gzip.open(folder/'normalized_reviews.jsonl.gz','rb') as src,(folder/'normalized_reviews.jsonl').open('wb') as dest:
    shutil.copyfileobj(src,dest)
actual=hashlib.sha256((folder/'normalized_reviews.jsonl').read_bytes()).hexdigest()
if actual!='52b19d06ac487d290bf22b7464249b0cc55cf06f4a8f7649a0a3b315292c0199':
    raise SystemExit('Bundled corpus checksum mismatch; refusing deployment.')
print('Deployment corpus checksum verified')
