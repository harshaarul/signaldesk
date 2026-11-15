"""Export authored slide notes verbatim, preserving paths, hashes and URLs."""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
notes=json.loads((ROOT/'artifacts/build/speaker_notes.json').read_text())
content='# Review II slide-by-slide speaker notes\n\n'+'\n\n'.join(f"## Slide {v['slide']}\n\n{v['notes']}" for v in notes)+'\n'
(ROOT/'deliverables/Review_II_Speaker_Notes.md').write_text(content)
