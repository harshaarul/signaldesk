# Amazon Electronics: 100,500 distinct real review texts

The application input is `normalized_reviews.jsonl`. Read `provenance.json` for exact source URLs, exclusions, hashes, metadata coverage, and limitations. The full research explanation is `research/real_corpus.md` at the project root.

This is a historical, product-ordered sample of the official Amazon Reviews 2018 Electronics 5-core archive. All 100,500 retained texts are globally unique after contact-pattern redaction, casefolding, and punctuation/whitespace normalization. The sample covers 2,448 real ASINs with publisher metadata; it is not laptop-only or population-representative.

Reproduce from the project root with:

```sh
python3 scripts/acquire_real_reviews.py --target 100500
```

The `.gz.part` files are intentionally incomplete archive prefixes cached with bounded HTTP Range requests, not full gzip archives. Normalized records omit reviewer names and pseudonymize IDs. Raw local research files preserve source content and may contain identifiers. No blanket permissive license for the underlying corpus was verified; public access is not unrestricted redistribution permission. Cite [Ni, Li, and McAuley (2019)](https://aclanthology.org/D19-1018/).
