# SignalDesk — User manual

## 1. What you receive

SignalDesk analyzes customer reviews, groups reported issues by product, explains their priority scores, and keeps a record of investigation decisions. The complete ZIP contains the application, two trained models, the normalized Amazon Electronics review corpus, research results, and a one-page quick guide.

The corpus contains 100,500 historical public reviews across 2,448 products. Source dates are preserved. These are research observations, not a live connection to Amazon or independently verified defects. The application currently analyzes English text.

## 2. First-time setup on macOS

1. Extract `SignalDesk_Complete.zip` into a writable folder, such as Downloads or Documents. Open the extracted `SignalDesk` folder. Keep its contents together.
2. Double-click **Open_SignalDesk.command**.
3. Leave the Terminal window open. The launcher checks the folder, downloads a private supported Python if needed, creates its own environment, installs the required packages and checks the model/data files. It opens the browser once the application is ready.

The first setup needs internet. You do not need to install Python, Homebrew, a database server or a paid AI service yourself. The app uses Python 3.9-3.12; if the Mac's default Python is newer or older, the launcher downloads a private Python 3.12 inside `.signaldesk/runtime/`. It leaves the Mac's existing Python and shell profiles unchanged. Runtime downloads use Astral's official uv installer and Python distributions; package versions are pinned in `requirements.txt`.

If you already have the older project, extract `SignalDesk_Launcher_Update.zip` beside the existing `SignalDesk` folder and double-click its launcher. It searches the current folder and neighboring `SignalDesk` folder. You can also copy `Open_SignalDesk.command` into the existing project folder. Keep your existing `data/signaldesk.sqlite3` so saved work is retained.

The launcher automatically extracts the compressed public review file when needed and verifies its checksum. Missing or corrupted project code/models are reported as an incomplete download; extract the complete project ZIP again rather than substituting different model files. Existing imported feedback and saved investigation decisions are not deleted by setup.

Initial review analysis can continue after the browser opens. Wait for the workspace to show Ready. This is processing with existing models, not training.

## 3. Start and stop after setup

Double-click **Open_SignalDesk.command** each time. It reuses the installed environment and repairs missing packages when necessary. If this project is already running, it opens the existing server. If the usual port is occupied by another application, it chooses another port automatically and opens the correct address.

Keep the Terminal window open while working. Stop with **Control+C** in that window. Closing the browser alone does not stop the server. No training is required.

The older `Setup_Project.command` performs automatic setup only; `Start_Project.command` performs automatic setup and launch. Both now call the same launcher. Terminal users can use `./run.sh` to set up and run without opening a browser, or `./run.sh --port 8766` for a specific port. Setup/server logs are saved in `.signaldesk/logs/`.

On Linux, run `bash Open_SignalDesk.command` and use `xdg-open` or the printed browser address. Native Windows is not supported by the current file-lock implementation; use Windows Subsystem for Linux (WSL). Do not copy `.venv` or `.signaldesk` from another operating system.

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

Choose the CSV and import it. The app validates the entire upload before saving; invalid rows reject the import. The local HTTP limit is 250,000 rows and 128 MiB. The free online deployment instead allows 5,000 rows and 5 MiB, may reset changes after a restart, and reserves large-corpus reanalysis for the laptop application. A successful import creates a separate dataset and schedules analysis. It does not train a new sentiment model. For larger prepared JSONL corpora, use `scripts/load_corpus.py`; see README for the command and metadata checks.

## 6. Training versus processing — what happens locally

**Training** fits a model from examples. **Processing/inference** applies an already trained model to reviews. Both models are included in `artifacts/`; routine startup uses them without retraining.

The saved evaluation records describe these completed experiments:

| Component | Recorded local experiment | Meaning |
|---|---|---|
| Aspect sentiment model | SemEval laptop training data; gold-aspect test accuracy 66.93%, macro F1 0.6050 | Conditional sentiment benchmark, not Amazon issue-extraction accuracy |
| General-review sentiment model | 78,049 training reviews; 22,451 held-out reviews from separate products; accuracy 87.36%, macro F1 0.6469 | Labels derived from review stars; weak supervision |
| Full-corpus processing | 100,500 reviews; 13,431 issue groups; 137,331 evidence links | Operational processing result, not an accuracy test |

Recorded results and limitations are in `artifacts/metrics_review_sentiment.json`, `artifacts/metrics_v2_real_corpus.json`, `artifacts/real_corpus_benchmark.json` and `engine/EVALUATION_AUDIT.md`. The aspect model can make mistakes on electronics reviews, and neutral whole-review predictions are weak. Review evidence before acting.

**Optional training is for study, not a promised improvement.** A checked same-data run reproduced the current accuracy and macro F1. You do not need to train anything to run or deploy the application. If you want to reproduce the method, run `./Train_Project.command --check` and then `./Train_Project.command`. Candidate models and their comparison report are saved in a new `artifacts/training_runs/` folder; the working models remain unchanged. See the root README for training sizes, limitations and requirements for a valid improvement experiment.

**Optional: reprocess the existing Amazon corpus.** Stop the server, then run:

```sh
.venv/bin/python scripts/load_corpus.py data/public/amazon_100k/normalized_reviews.jsonl --metadata data/public/amazon_100k/provenance.json --id amazon-100k --reanalyze
```

This reruns inference and saves a new timing receipt. It does not train the models. Normal imports and scoring-policy changes also run inference using the saved models.

## 7. Data, GitHub and backups

The portable ZIP includes the normalized review corpus and models, but excludes your live SQLite database, imported private feedback, saved action decisions, virtual environment and raw source downloads. A fresh extraction therefore rebuilds analysis and starts its own action history.

Your running application's database is `data/signaldesk.sqlite3`. For a consistent manual backup, stop the server and copy the database and any companion `-wal` / `-shm` files together to a private backup folder. Retain a copy of the project and its model artifacts too. Do not publish this database to GitHub.

The normalized corpus is intentionally ignored by Git: it is about 105 MiB and retains upstream research-data terms. A GitHub checkout includes a compressed corpus; extract it using the README command, or copy the extracted corpus from the complete ZIP before first launch. Models belong in `artifacts/`. Alternatively, `scripts/acquire_real_reviews.py` can acquire data from the recorded publisher source when network access and upstream availability permit. A new acquisition is not guaranteed to be byte-identical; check provenance rather than substituting old evaluation results.

## 8. Troubleshooting

| Symptom | Action |
|---|---|
| “Permission denied” for a launcher | In Terminal in the project folder, run `bash Open_SignalDesk.command`. |
| macOS prevents opening a downloaded launcher | Use Terminal in the extracted folder and run `bash Open_SignalDesk.command`. Keep the project from a trusted source. |
| Model packages missing | Run Open_SignalDesk.command; it installs or repairs the pinned packages automatically. |
| Python 3.13+ / package installation fails | Use the new automatic launcher. It downloads a supported private Python instead of using an incompatible default. |
| Address already in use | The new launcher reuses a healthy SignalDesk server or chooses another free port. |
| Browser cannot connect | Check that the server Terminal is still running and use its actual port. Start the server before refreshing. |
| Only supplemental datasets appear | Check that `data/public/amazon_100k/normalized_reviews.jsonl` and `provenance.json` were extracted; Git alone omits the large corpus. Restart after restoring them. |
| Analysis still running | Inspect progress and the server Terminal. Leave the process running. Interrupted jobs can be retried on the next normal startup. |
| CSV rejected | Use the supplied template, preserve CSV quoting and examine the reported invalid row. Do not exceed the upload limits. |

For support, record the command, Python version, exact error, and relevant server output without sharing credentials or private review text. Source attribution and dataset sampling details are in `data/public/amazon_100k/provenance.json` and `research/real_corpus.md`.
