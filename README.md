# SignalDesk

**Explainable Enterprise Decision Intelligence Framework for Business Issue Prioritization from Unstructured Enterprise Data**  
Harsha A · 22MID0111 · CSI4901 · Guide: Dr. Srihari Mandava

SignalDesk is a local customer-feedback analysis application. It processes **100,500 globally distinct real Amazon review texts across 2,448 products**, extracts product issues, runs two trained sentiment classifiers and a transparent priority policy, retrieves source evidence, and stores investigation decisions. The main workspace uses the acquired Amazon corpus. Historical review dates are preserved; the dashboard does not claim live store monitoring.

## Run

For the complete distribution including the 100,500-review corpus, download `SignalDesk_Review_II_Complete.zip` from the [private GitHub release](https://github.com/harshaarul/signaldesk/releases/tag/review-ii-v2). A source clone omits the large corpus; copy it from that ZIP before launch to reproduce the Amazon workspace.

Start with [USER_MANUAL.html](USER_MANUAL.html) (printable) or [USER_MANUAL.md](USER_MANUAL.md) for setup, daily use, imports, backups and optional retraining.

Double-click **Start_Project.command**, or run `./run.sh` and open **http://127.0.0.1:8765** after setup. Keep the server terminal open. Use `./run.sh --port 8766` if the default port is occupied.

On a fresh Mac with Python 3.9–3.12, run **Setup_Project.command** once. It creates an isolated `.venv` and installs the pinned model dependencies in `requirements.txt`. After that, analysis needs no paid API or internet connection. The saved model is loaded locally. The service listens only on the local computer.

If the database is absent, the launcher imports the bundled normalized Amazon reviews and analyzes them. Progress is visible in the app. The first analysis takes longer than subsequent starts. Importing a corpus never deletes existing datasets or action decisions.

## Main workflow

1. Open **Overview** with the Amazon Electronics corpus selected. Counts, product IDs, dates and issue rankings come from the SQLite database.
2. Open **Issue queue**. Search products or issue names; filter and compare priority, complaint count and negative-sentiment ordering. Results are paginated on the server.
3. Select an issue to inspect every score contribution, extracted complaint snippets and full original review text. The drawer starts with eight evidence records and retrieves additional pages on demand.
4. Assign a status, owner, due date and investigation note. The **Action tracker** uses the same persisted decisions; the audit trail records each change.
5. Export all issues as CSV, a brand-specific action report as printable HTML, a complete JSON evidence bundle, or source reviews as CSV. Reports are generated from stored analysis and decisions.
6. Import new enterprise feedback as CSV. Use the downloadable template for the schema. HTTP imports support up to 250,000 rows and 128 MiB; invalid rows reject the entire import. Larger JSONL corpora use the command-line loader.
7. Change policy weights in **Method & scoring** and run a new analysis. Background jobs save progress and completion history in SQLite. Interrupted jobs are retried on normal server startup.

The small fictional enterprise scenario and SemEval benchmark remain available as explicitly named supplemental datasets. They are not the default source of the main results.

## Real data and reproducibility

Acquisition script: `scripts/acquire_real_reviews.py`  
Normalized corpus: `data/public/amazon_100k/normalized_reviews.jsonl`  
Provenance, exact counts, sampling method, source URLs and checksums: `data/public/amazon_100k/provenance.json`  
Acquisition notes: `research/real_corpus.md`  
Measured import, analysis, persisted evidence and dashboard size: `artifacts/real_corpus_benchmark.json`

The source is the public Amazon Electronics research dataset released by McAuley Lab. Reviews are real; metadata comes from the corresponding publisher data. Missing metadata is left missing. The selected corpus is a convenience sample of a product-ordered historical dataset, not a representative sample of today's electronics market. Reviews are observations and allegations, not independently verified defects. No synthetic priority labels, sales counts, revenue estimates or live timestamps are substituted.

To load a separately acquired corpus while the app is stopped:

```bash
.venv/bin/python scripts/load_corpus.py data/public/amazon_100k/normalized_reviews.jsonl \
  --metadata data/public/amazon_100k/provenance.json --id amazon-100k
```

Use `--reanalyze` only to recompute an already imported corpus. The loader writes an actual run receipt to `artifacts/real_corpus_benchmark.json`. Original source files and the persisted normalized text remain separately identifiable. Email addresses and phone-like strings are redacted during import; this is not comprehensive anonymization.

## Implementation

- Python HTTP application with SQLite WAL transactions, indexed issue tables, paginated evidence and source records.
- Atomic CSV/JSON ingestion and a chunked JSONL importer; product-specific text deduplication.
- Automatic electronics-aspect detection, batched TF-IDF/logistic-regression aspect sentiment and an electronics whole-review classifier for general feedback; explicit negation, direct sentiment and physical-incident guards.
- Six-factor additive priority policy with an explicitly disclosed safety escalation floor. Factor weights and contributions are inspectable.
- Persistent analysis jobs, complete evidence storage, server-side filtering and bounded dashboard responses.
- Human investigation workflow and an append-only decision audit trail.
- Portable local launch/setup scripts and pinned numerical dependencies.

Priority scores are policy outputs, not learned probabilities or root-cause diagnoses. Metadata completeness describes availability of fields, not whether a claim is true. Complaint prevalence uses reviews as its denominator, never units sold. Safety wording creates a review flag; it does not establish a safety incident. The system exports reports but does not send messages, delist brands or impose sanctions.

## Evaluation

The saved sentiment model was trained on the official SemEval laptop training split, with the exact train/test text overlap removed from training. The unchanged test split contains 638 non-conflict annotated aspect terms. Gold-aspect sentiment accuracy is **66.93%**, macro F1 **0.6050**. These are conditional sentiment results; they are not automatic issue-extraction accuracy on the Amazon corpus. Deployment detects its own aspects and combines model predictions with explicit language rules.

A second model handles general reviews that do not contain a supported aspect. It learns electronics review polarity from star-rating proxy labels: 1–2 negative, 3 neutral, 4–5 positive. Its fixed split uses **78,049 training reviews from 1,958 products** and **22,451 held-out reviews from 490 different products**, with no product overlap and no test tuning or refit. Held-out accuracy is **87.36%**, macro F1 **0.6469**; neutral-class F1 is only **0.3216**. Ratings and product IDs are never input features. These labels are weak supervision, not independent aspect or business-priority annotations. The operational corpus includes training reviews, so aggregate dashboard counts do not constitute another accuracy test.

The independent accessibility-priority experiment is a separate domain: text-model macro F1 **0.5417**, NDCG@10 **0.8078**; the rating baseline performs better at **0.6785** and **0.8868** respectively. These results remain disclosed rather than being presented as evidence that the business priority policy is validated.

Run regression tests with:

```bash
.venv/bin/python -m pytest tests -q
```

Install `scripts/requirements-eval.txt` to reproduce the full experiments with `./scripts/run_evaluation.sh`. Numerical protocols and predictions are in `artifacts/metrics.json`, `engine/EVALUATION_AUDIT.md`, and `research/research_findings.md`. The real-corpus receipt describes actual local performance; it is not a concurrent-user or production availability guarantee.

Reproduce the electronics model with `.venv/bin/python scripts/train_review_sentiment.py` and the full automatic pipeline benchmark with `.venv/bin/python scripts/evaluate_deployment_v2.py`. With the server running, `.venv/bin/python scripts/verify_real_application.py` checks every issue page, all 100,500 source-export records, the source checksum, scoped exports and evidence pagination. The regression suite currently contains **106 passing tests**.

## Project files

| Folder | Contents |
|---|---|
| `app/` | HTTP service and browser interface |
| `engine/` | Aspect extraction, deployed sentiment model adapter, scoring |
| `data/public/` | Acquired reviews, benchmark corpora and provenance |
| `data/demo/` | Explicit fictional test scenarios |
| `scripts/` | Acquisition, loading, evaluation and document builds |
| `tests/` | Engine and HTTP integration regressions |
| `artifacts/` | Trained model, actual results and validation receipts |
| `research/` | Primary sources, comparable systems and research gaps |
| `deliverables/` | Review II presentation, report and presenter materials |

## Scope

This is a working single-user application running on this Mac. Shared enterprise deployment would additionally require access control, backups, workload isolation and a representative enterprise acceptance study. Independent product-priority annotation, Tamil/multilingual NLP, and visual/audio/video evidence analysis are separate work; the application does not claim those capabilities. Guide approval and paper submission status remain pending unless genuine evidence is supplied.

Upstream datasets retain their original terms and attribution. Public access is not a blanket commercial redistribution license. No confidential enterprise data has been acquired or published. Existing source documents and previous user files are preserved.
