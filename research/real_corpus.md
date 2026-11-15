# Real public review corpus used by the application

The final application corpus contains **100,500 real Amazon reviews with 100,500 globally distinct normalized texts**, covering **2,448 products** and **81,795 distinct public reviewer identifiers**. It is a reproducible research sample from the publisher’s **Amazon Reviews 2018, Electronics 5-core** archive. It contains no generated reviews, invented product names, fabricated sales figures, or fabricated dates.

This replaces the earlier 5,386-row Amazon 2023 convenience sample as the application’s main public-data demonstration. It also supersedes an intermediate 100,500-row acquisition that only deduplicated within ASIN. The final version removes identical normalized text across all ASINs, including text repeated across product variants.

## Verified source

The [publisher’s Amazon Reviews 2018 documentation](https://cseweb.ucsd.edu/~jmcauley/datasets/amazon_v2/index.html) lists **6,739,590 Electronics 5-core reviews**. The corresponding full Electronics collection contains 20,994,353 reviews and metadata for 786,868 products. The 5-core property belongs to the publisher’s complete subset; our further filtered sample does not inherit that guarantee.

Downloads use the working official McAuleyLab mirror:

- [Review archive](https://mcauleylab.ucsd.edu/public_datasets/data/amazon_v2/categoryFilesSmall/Electronics_5.json.gz)
- [Product metadata archive](https://mcauleylab.ucsd.edu/public_datasets/data/amazon_v2/metaFiles2/meta_Electronics.json.gz)
- [Mirror documentation](https://mcauleylab.ucsd.edu/public_datasets/data/amazon_v2/index.html)

Dataset citation: Jianmo Ni, Jiacheng Li, and Julian McAuley. 2019. *Justifying Recommendations using Distantly-Labeled Reviews and Fine-Grained Aspects*. EMNLP-IJCNLP, pp. 188–197. DOI: [10.18653/v1/D19-1018](https://aclanthology.org/D19-1018/).

## Actual acquisition and validation

| Measurement | Final observed value |
|---|---:|
| Review source rows inspected | 119,624 |
| Retained reviews / globally unique normalized texts | 100,500 |
| Duplicate text exclusions | 19,091 |
| Empty or missing review text | 14 |
| Empty after normalization | 19 |
| All exclusions | 19,124 |
| Products / ASINs | 2,448 |
| Distinct source reviewer IDs | 81,795 |
| Metadata source rows inspected | 14,039 |
| Products matched to real metadata | 2,448 / 2,448 |
| Reviews with real source product title | 100,500 / 100,500 |
| Reviews with nonempty source brand field | 100,463 / 100,500 (99.9632%) |
| Reviews with email/phone-pattern redaction | 120 |
| Original review dates | 1999-06-13 through 2018-05-11 |
| Mean retained reviews per product | 41.054 |
| Products with at least 20 retained reviews | 750 |
| Largest retained product review group | 3,783 |

The final normalization file passed the application’s `validate_records` function in batches: zero rejected records and zero additional text changes. An independent complete-file pass confirmed 100,500 distinct IDs and 100,500 globally distinct normalized texts. The final application import and model processing are measured separately in `artifacts/real_corpus_benchmark.json`; dataset download time must not be presented as inference performance.

Observed star counts are 6,014 one-star, 4,088 two-star, 7,356 three-star, 18,055 four-star, and 64,987 five-star reviews. These are original overall ratings, not human labels for individual aspects or business priority.

## Reproduction and traceability

Run from the project root:

```sh
python3 scripts/acquire_real_reviews.py --target 100500
```

The downloader requests bounded 4 MiB HTTP byte ranges, caches them, and stops as soon as the selected rows and matching metadata are obtained. The retained compressed prefixes are **24 MiB of reviews and 20 MiB of metadata**; the full remote files are approximately 1.25 GB and 1.20 GB respectively. The `.gz.part` files are intentionally incomplete prefixes and must not be described as complete archives. HTTP ETags, last-modified values, complete remote lengths, local byte counts, and SHA-256 hashes are recorded in `provenance.json`. An existing cache can resume the acquisition without re-downloading those bytes. The measured 25.087-second final acquisition pass reused 36 MiB cached by the preceding pass; it is not a cold-download benchmark.

Selection is deterministic: inspect source rows in file order, retain the first eligible occurrence of each normalized text, and stop at 100,500. Deduplication first strips text, redacts email/phone patterns, casefolds it, replaces non-word runs with spaces, and strips again. It removes both copied variant reviews and independently written identical short reviews. There is no fuzzy matching. Product ordering and the stop boundary affect which records survive.

Product IDs are original ASINs. Product titles and brand strings come exclusively from matching source metadata, with HTML entities decoded. An absent brand is explicitly recorded as unavailable; it is never inferred from the title. Source reviewer IDs are deterministically pseudonymized; reviewer names do not enter the normalized application records. Original Unix timestamps become UTC ISO timestamps. Source text, source-line ordinal, original-record SHA-256, and metadata-line ordinal permit inspection of every record’s provenance.

Final normalized JSONL SHA-256:

```text
52b19d06ac487d290bf22b7464249b0cc55cf06f4a8f7649a0a3b315292c0199
```

Files are in `data/public/amazon_100k/`:

- `normalized_reviews.jsonl`: application input with real text, dates, ASINs, product titles, source brands, ratings, pseudonymous reviewer IDs, and provenance.
- `provenance.json`: complete counts, exclusions, source URLs/headers, selection method, limitations, and file hashes.
- `products.jsonl`: selected ASINs, retained counts, and source metadata fields.
- `raw_reviews.jsonl` and `raw_metadata.jsonl`: retained original public source rows for local research inspection.
- `review_index.jsonl`: normalized record ID mapped to source-line ordinal and source-record hash.
- `*_source.gz.part` and companion JSON files: bounded cached byte prefixes and HTTP metadata.
- `acquisition.log`: measured acquisition progress.

## What this corpus establishes

It supports an actual application run over more than 100,000 distinct public review texts, multiple products and source brands, repeated issues per product, historical filtering, source-evidence inspection, and report/export functionality. It does **not** establish model accuracy, business-priority validity, causal root causes, current defect rates, or real enterprise outcomes. Those require separate labeled evaluation and domain-expert validation.

This is historical broader electronics data, including accessories and catalog anomalies. It is not laptop-only, random, current, or representative of enterprise complaints. Source brand fields can contain noisy catalog strings and are not verified manufacturer identities. Review observations have no sales denominator. No recall, delisting, or supplier penalty should be inferred automatically from a model score. The provided enterprise workflow remains a human review process.

## Access and rights

The publisher publicly provides the research corpus and requests citation. No explicit blanket permissive license for the underlying Amazon review text or product metadata was verified. The paper’s publication license does not license the corpus. Public accessibility does not establish unrestricted redistribution or commercial reuse. Keep raw data as local academic research material and review source rights before distributing a corpus copy. Raw source files can contain public reviewer names and other identifiers; the application input omits reviewer names and redacts common contact patterns, without claiming complete anonymization.
