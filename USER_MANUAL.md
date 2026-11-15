# SignalDesk — User manual

## 1. What you receive

SignalDesk analyzes customer reviews, groups reported issues by product, explains their priority scores, and keeps a record of investigation decisions. The complete ZIP contains the application, two trained models, the normalized Amazon Electronics review corpus, research results, and Review II presentation/report.

The corpus contains 100,500 historical public reviews across 2,448 products. Source dates are preserved. These are research observations, not a live connection to Amazon or independently verified defects. The application currently analyzes English text.

## 2. First-time setup on macOS

1. Extract `SignalDesk_Review_II_Complete.zip` to a normal writable folder, such as Documents. Open the extracted `SignalDesk` folder. Keep its files together.
2. Install Python 3.9–3.12 if you do not have a supported interpreter. Python 3.11 or 3.12 is suitable. The pinned packages do not support Python 3.13 or later.
3. In Terminal, type `cd `, drag the extracted SignalDesk folder onto the Terminal window, and press Return. The space after `cd` matters.
4. Run the following commands in that folder:

```sh
chmod +x Setup_Project.command Start_Project.command run.sh
./Setup_Project.command
./Start_Project.command
```

Setup creates a `.venv` environment and downloads the pinned Python packages. Internet access is needed for setup. No paid API, API key, or database account is needed. If `python3` selects an unsupported version, create the environment with your supported interpreter first (for example `python3.12 -m venv .venv`), then run `.venv/bin/python -m pip install -r requirements.txt` and start the project.

The browser opens at **http://127.0.0.1:8765**. Keep the server Terminal window open. If the browser has not opened automatically, enter that address manually. The service is accessible on this computer only.

On first launch, the app imports the included corpus and runs analysis in the background. Keep it open until the dataset is ready; progress appears in the interface. Subsequent launches use the saved database. The original local run recorded about 142 seconds for import, analysis and saving; another computer can take longer.

## 3. Start and stop after setup

Double-click `Start_Project.command` on macOS, or open Terminal in the project folder and run:

```sh
./run.sh
```

Open http://127.0.0.1:8765. Stop the server with **Control+C** in its Terminal window. Closing the browser alone does not stop the server. Setup and model training are not needed on every start.

For Linux, use Python 3.9–3.12 to create `.venv`, install `requirements.txt`, then run `./run.sh` and open the URL manually. The `.command` browser launcher is specific to macOS. Native Windows is not supported by the current process-lock implementation; use a Linux environment such as WSL with a Linux Python environment. Do not copy a macOS `.venv` to another machine.

## 4. Use the application

1. **Overview:** select the Amazon Electronics dataset. Review totals and the issue queue summarize saved analysis. The small fictional enterprise scenario and SemEval dataset are separately labelled.
2. **Issue queue:** search a product or issue; filter by priority, brand and investigation status. Change ordering to compare priority, complaint count and negative sentiment. Use pagination to reach later results.
3. **Inspect an issue:** select its row. Inspect score contributions, evidence snippets and the original review. Use Load more to retrieve additional evidence. A safety flag is a prompt to verify the reported experience.
4. **Record a decision:** set an owner, due date, status and investigation note, then save. Use Action tracker and the audit history to follow these decisions after restarting.
5. **Export:** open Export report. Select a brand when you need a scoped report. Download a priority CSV, printable HTML action report, full JSON evidence bundle, or source-review CSV. HTML can be printed or saved as PDF from your browser. Exports are downloaded locally; the app does not email the brand.
6. **Model evaluation:** inspect the two models and their evaluation boundaries. Metadata completeness measures field availability, not whether a complaint is true.
7. **Scoring policy:** inspect or change policy weights and run analysis. Wait for the job to complete before comparing the updated queue. Priority is a transparent policy output, not a trained probability of failure.

## 5. Import your own feedback

Use Import feedback and download the CSV template from the interface. The columns are:

```text
id,text,product_id,product_name,brand,source,created_at,customer_id,rating
```

`text` is required. Use stable unique IDs, meaningful product identifiers, ISO dates such as `2026-11-15`, and a numerical rating when available. Keep CSV quotes around text containing commas or newlines. Missing enterprise information should remain missing rather than be invented. Avoid uploading customer names, email addresses, credentials or other unnecessary personal information.

Choose the CSV and import it. The app validates the entire upload before saving; invalid rows reject the import. The HTTP limit is 250,000 rows and 128 MiB. A successful import creates a separate dataset and schedules analysis. It does not train a new sentiment model. For larger prepared JSONL corpora, use `scripts/load_corpus.py`; see README for the command and metadata checks.

## 6. Training versus processing — what happens locally

**Training** fits a model from examples. **Processing/inference** applies an already trained model to reviews. Both models are included in `artifacts/`; routine startup uses them without retraining.

The saved evaluation records describe these completed experiments:

| Component | Recorded local experiment | Meaning |
|---|---|---|
| Aspect sentiment model | SemEval laptop training data; gold-aspect test accuracy 66.93%, macro F1 0.6050 | Conditional sentiment benchmark, not Amazon issue-extraction accuracy |
| General-review sentiment model | 78,049 training reviews; 22,451 held-out reviews from separate products; accuracy 87.36%, macro F1 0.6469 | Labels derived from review stars; weak supervision |
| Full-corpus processing | 100,500 reviews; 13,431 issue groups; 137,331 evidence links | Operational processing result, not an accuracy test |

Recorded results and limitations are in `artifacts/metrics_review_sentiment.json`, `artifacts/metrics_v2_real_corpus.json`, `artifacts/real_corpus_benchmark.json` and `engine/EVALUATION_AUDIT.md`. The aspect model can make mistakes on electronics reviews, and neutral whole-review predictions are weak. Review evidence before acting.

**Optional: reproduce review-model training.** Stop the app first, preserve the existing model/results if you need the original experiment, and run these commands from the project folder:

```sh
.venv/bin/python -m pip install -r scripts/requirements-eval.txt
.venv/bin/python scripts/train_review_sentiment.py
```

This uses the included corpus and overwrites the review model, model card, split/prediction exports and corresponding metrics. It does not refresh saved dashboard analysis automatically. Restart the application and request analysis again to use the newly saved model for existing datasets. To reproduce the broader experiments, inspect `scripts/README.md` and `scripts/run_evaluation.sh` before running them; they write experiment outputs.

**Optional: reprocess the existing Amazon corpus.** Stop the server, then run:

```sh
.venv/bin/python scripts/load_corpus.py data/public/amazon_100k/normalized_reviews.jsonl --metadata data/public/amazon_100k/provenance.json --id amazon-100k --reanalyze
```

This reruns inference and saves a new timing receipt. It does not train the models. Normal imports and scoring-policy changes also run inference using the saved models.

## 7. Data, GitHub and backups

The portable ZIP includes the normalized review corpus and models, but excludes your live SQLite database, imported private feedback, saved action decisions, virtual environment and raw source downloads. A fresh extraction therefore rebuilds analysis and starts its own action history.

Your running application's database is `data/signaldesk.sqlite3`. For a consistent manual backup, stop the server and copy the database and any companion `-wal` / `-shm` files together to a private backup folder. Retain a copy of the project and its model artifacts too. Do not publish this database to GitHub.

The normalized corpus is intentionally ignored by Git: it is about 105 MiB and retains upstream research-data terms. A GitHub source checkout therefore needs the corpus copied from the complete ZIP into `data/public/amazon_100k/` before first launch for the same 100,500-review workspace. Models belong in `artifacts/`. Alternatively, `scripts/acquire_real_reviews.py` can acquire data from the recorded publisher source when network access and upstream availability permit. A new acquisition is not guaranteed to be byte-identical; check provenance rather than substituting old evaluation results.

## 8. Troubleshooting

| Symptom | Action |
|---|---|
| “Permission denied” for a launcher | Run the `chmod +x` command in section 2, then launch from Terminal. |
| macOS prevents opening a downloaded launcher | Use Terminal in the extracted folder and run `sh Setup_Project.command`, then `sh Start_Project.command`. Keep the project from a trusted source. |
| Model packages missing | Run setup once using a supported Python version. Check that `.venv/bin/python` exists in this extracted folder. |
| Python 3.13+ / package installation fails | Create `.venv` with Python 3.11 or 3.12 and install `requirements.txt`. |
| Address already in use | An existing server may be running. Otherwise use `./run.sh --port 8766` and open http://127.0.0.1:8766. |
| Browser cannot connect | Check that the server Terminal is still running and use its actual port. Start the server before refreshing. |
| Only supplemental datasets appear | Check that `data/public/amazon_100k/normalized_reviews.jsonl` and `provenance.json` were extracted; Git alone omits the large corpus. Restart after restoring them. |
| Analysis still running | Inspect progress and the server Terminal. Leave the process running. Interrupted jobs can be retried on the next normal startup. |
| CSV rejected | Use the supplied template, preserve CSV quoting and examine the reported invalid row. Do not exceed the upload limits. |

For support, record the command, Python version, exact error, and relevant server output without sharing credentials or private review text. Source attribution and dataset sampling details are in `data/public/amazon_100k/provenance.json` and `research/real_corpus.md`.
