<div align="center">

<img src="docs/banner.svg" width="100%" alt="SignalDesk - turn customer feedback into an evidence-backed investigation queue" />

**Read the feedback. Understand the issue. Decide what to investigate.**

[Start here](#run-on-a-laptop) · [Architecture](#how-the-system-works) · [Models and results](#models-and-results) · [Training](#does-more-training-help) · [Deployment](DEPLOYMENT.md) · [Simple guide](deliverables/SignalDesk_Quick_Guide.pdf)

![Python](https://img.shields.io/badge/Python-3.9–3.12-3776AB?style=flat-square&logo=python&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-persistent_workspace-003B57?style=flat-square&logo=sqlite)
![scikit-learn](https://img.shields.io/badge/scikit--learn-two_local_models-F7931E?style=flat-square)
![Data](https://img.shields.io/badge/real_reviews-100%2C500-3554C5?style=flat-square)

</div>

## What SignalDesk does

A manager has hundreds of reviews describing battery problems, delivery complaints and minor cosmetic issues. Reading a sentiment chart does not tell them which product issue to investigate first. SignalDesk turns that feedback into a product-specific queue, explains each score, links back to the original reviews and records the person's investigation decision.

| Capability | What a user can do |
|---|---|
| Import feedback | Upload customer reviews or support tickets as a CSV file |
| Investigate recurring issues | Search and filter grouped issues by product, brand and priority |
| Read the reason | Inspect each score contribution and every supporting review |
| Keep a decision history | Save an owner, due date, status and investigation note |
| Share findings | Download a brand report, issue table or complete evidence bundle |
| Run locally | Use saved models and SQLite without a paid AI service |

**For a recruiter:** the implementation includes two evaluated machine-learning models, batched inference, transactional imports, database-backed pagination, persistent jobs, report exports and an auditable investigation workflow. The historical corpus contains **100,500 distinct review texts across 2,448 products**. Its recorded analysis produced **13,431 issue groups and 137,331 evidence links**. Those are operational counts, not proof that every detected issue is correct.

## Run on a laptop

**Use the complete ZIP for the easiest setup.** Download `SignalDesk_Complete.zip` from the [latest release](https://github.com/harshaarul/signaldesk/releases/latest), then extract it. It includes the review dataset and trained models. Do not run inside the ZIP preview.

On macOS, **double-click `Open_SignalDesk.command`** in the extracted folder. It checks the project, finds a compatible Python, downloads a private Python 3.12 if needed, creates the application environment, installs the pinned packages, verifies the data and both models, and opens the browser when the server is ready. No Homebrew, administrator password or separate Python setup is needed. First setup needs internet; later launches reuse the installed software.

If you already downloaded an older copy, get `SignalDesk_Launcher_Update.zip` from the same release. Extract it beside the existing `SignalDesk` folder and double-click its `Open_SignalDesk.command`, or copy that file into the existing project folder.

Keep the Terminal window open while using the application. Stop with **Control+C**. `Setup_Project.command` and `Start_Project.command` now use the same automatic launcher, so the older shortcuts remain usable. Command-line users can run `./run.sh`; it performs the same checks without opening a browser.

The first app launch imports the bundled reviews into a local database and analyzes them. Later launches reopen the saved workspace. Initial analysis may continue after the browser opens; wait for the dataset to show Ready. It applies the existing models and does not retrain them.

On Linux, run `bash Open_SignalDesk.command`; a browser opens through `xdg-open` if available. Native Windows is not supported by the Unix file-lock implementation; use Windows Subsystem for Linux (WSL). Do not transfer a virtual environment between operating systems.

<details>
<summary><strong>Prefer a Git clone?</strong></summary>

```sh
git clone https://github.com/harshaarul/signaldesk.git
cd signaldesk
bash Open_SignalDesk.command --setup-only
```

The launcher automatically extracts and checksum-verifies the compressed corpus included in a Git clone. Start it with:

```sh
bash Open_SignalDesk.command
```

The complete ZIP already contains the extracted file. Dataset provenance and upstream terms remain in `data/public/amazon_100k/`.

</details>

## A first walkthrough

1. Select the Amazon Electronics dataset on Overview.
2. Open Issue queue and select a product issue.
3. Read the original evidence and score breakdown. Use Load more for additional reviews.
4. Save an investigation owner, status, due date and note.
5. Find that decision in Action tracker and inspect its audit history.
6. Export a brand action report, priority CSV, JSON evidence bundle or source-review CSV.

Use Data sources to inspect provenance or import feedback. Use Model evaluation to understand the benchmarks and Scoring policy to inspect the ranking rules. Fictional demonstration data are explicitly labelled.

## How the system works

```mermaid
flowchart TB
    A[CSV imports or bundled review corpus] --> B[Validate, redact contacts and deduplicate]
    B --> C[(SQLite: original records and metadata)]
    C --> D[Detect supported product aspects]
    D --> E[Aspect sentiment model]
    D -->|No supported aspect| F[Whole-review sentiment model]
    E --> G[Language guards and product/issue grouping]
    F --> G
    G --> H[Transparent six-factor priority policy]
    H --> I[(SQLite: issues, evidence links and analysis jobs)]
    I --> J[Browser dashboard and report downloads]
    J --> K[Human investigation decision]
    K --> L[(Saved actions and append-only audit history)]
```

**Browser:** HTML, CSS and JavaScript render the workspace. **Server:** Python receives requests through a local Hypertext Transfer Protocol (HTTP) service. **Storage:** SQLite stores feedback, ranked issues, complete evidence, jobs and decisions. **Analysis:** scikit-learn loads two saved models; reviews are processed in batches. A background job saves progress while the browser remains usable.

The application uses indexed database queries to page through issues and evidence. It does not send the entire corpus to the browser. Imports validate all rows before committing, so a bad row does not leave a partly imported dataset. Analysis jobs can recover after an interrupted process.

### What the priority score means

The default policy combines severity (30%), complaint prevalence (25%), recent growth (10%), negative sentiment (10%), evidence completeness (15%) and customer reach (10%). Explicit physical-incident wording can trigger a disclosed safety escalation floor of 95/100. Every contribution is visible.

This policy helps decide what to **investigate**. It is not a learned defect probability, a physical root-cause diagnosis or an instruction to remove a brand. Complaint prevalence uses reviews, not products sold. Evidence completeness measures available fields, not whether a claim is true.

## Models and results

Two models handle different tasks. Their numbers cannot be merged into one overall accuracy.

| Model | Training data actually used | Held-out evaluation | Accuracy | Macro F1 |
|---|---|---|---:|---:|
| Aspect sentiment | 2,312 labelled laptop aspects from SemEval-2014 | 638 labelled aspects | 66.93% | 0.6050 |
| Whole-review fallback | 78,049 Amazon Electronics reviews, 1,958 products | 22,451 reviews, 490 different products | 87.36% | 0.6469 |

The aspect benchmark provides the correct aspect term to the classifier. Deployment detects aspects automatically, so 66.93% is **not** the accuracy of the complete extraction pipeline. The whole-review model uses star-derived labels: 1–2 stars negative, 3 neutral, 4–5 positive. These are imperfect proxy labels rather than independent linguistic judgments. Ratings are not input features.

### Why accuracy is higher than macro F1

Accuracy counts all correct predictions together. The review test set is heavily positive: a model predicting positive for everything would already reach **82.43% accuracy**, but only **0.3012 macro F1**. Macro F1 gives positive, neutral and negative classes equal weight. The trained model's F1 scores are **0.9403 positive**, **0.6787 negative** and **0.3216 neutral**, averaging **0.6469**. Neutral classification is the clearest weakness.

The **100,500** reviews were all processed by the application; they were not all held out from training. The separate Accessibility Rank experiment concerns app-accessibility priorities, not electronics issue priorities. Its rating baseline outperformed its text classifier; full results remain available rather than being presented as a successful validation of this policy.

### Data and evaluation boundaries

- The current corpus is a convenience sample of the historical Amazon Reviews 2018 Electronics 5-Core dataset, with review dates from 1999–2018. It is not today's market or a random sample.
- The whole-review split holds out products, not just random rows. Training and test products do not overlap.
- SemEval conflict-labelled aspects are excluded; an exact train/test sentence overlap is removed from training.
- There are no independent electronics issue-priority labels, calibrated defect probabilities or sales denominators.
- Source reviews may discuss other products; sentiment, issue grouping and safety flags need human verification.

Read [data provenance](data/public/amazon_100k/provenance.json), [evaluation audit](engine/EVALUATION_AUDIT.md) and [research sources](research/research_findings.md) for the detailed boundaries.

## Does more training help?

**Repeating the same training is not an improvement strategy.** A checked reproduction returned the same review accuracy and macro F1 as the bundled model. The active models were unchanged. Routine startup performs inference (applying models), not training.

There is no pool of unused labelled examples in the complete ZIP waiting to be consumed. The 22,451 held-out reviews are deliberately reserved for testing; folding them into training would invalidate the reported test comparison. The remaining reviews in the upstream public dataset have not been downloaded, cleaned or evaluated here.

Meaningful improvement work would require better-labelled electronics aspect examples, more informative neutral examples, a training-only validation split for model choices, and an untouched final test set. Human-labelled product issues and their priority would be needed to evaluate the business ranking itself. More data may help, but the amount and metric gain are unknown until tested; no percentage improvement is promised.

<details>
<summary><strong>Advanced: reproduce training without changing the working models</strong></summary>

The optional command exists for studying and verifying the method. It is not needed to run or deploy the app:

```sh
./Train_Project.command --check
./Train_Project.command
```

It trains both models in a new `artifacts/training_runs/<timestamp>/` folder, saves candidate models and `training_report.json`, and compares them with the saved baseline. Active files in `artifacts/` are checked for unchanged hashes. Use `--model review` or `--model aspect` to limit the run. A new `--output-dir` can be supplied; existing folders are refused.

Do not select a winner by repeatedly tuning on the final test results. This command deliberately does not activate candidates or update the dashboard. The legacy commands in `scripts/README.md` overwrite results and are intended for full research reproduction only.

</details>

## Deployment

The full laptop application and trained models remain the reference version. The free-host package opens the real precomputed 100,500-review workspace behind password protection. New uploads are capped at 5,000 rows / 5 MiB; large-corpus reanalysis stays in the laptop app. Free-host changes may reset after a restart, so download reports to keep them. A reverse proxy forwards web requests to the local application; no models are retrained during deployment. See [DEPLOYMENT.md](DEPLOYMENT.md) for the card-free hosting route and its limits. Render requested a card on this account and was not deployed. Configuration files alone are not a claim that the website is live.

## Where to study the code

| Path | What to read there |
|---|---|
| `app/static/` | Browser layout, filters, dialogs and downloads |
| `app/server.py` | Request handling, imports, SQLite queries, jobs and actions |
| `engine/pipeline.py` | Aspect detection, issue grouping, guards and priority policy |
| `engine/sentiment_model.py` | Loading saved models and batched predictions |
| `scripts/train_models.py` | Safe candidate training and baseline comparison |
| `scripts/train_review_sentiment.py` | Review-model features, product split and labels |
| `scripts/evaluate.py` | Aspect-model training and benchmark experiments |
| `tests/` | Analysis and HTTP integration regression tests |
| `artifacts/` | Saved models, model cards, predictions and measured results |
| `data/public/` | Research datasets, sampling details, source links and terms |
| `USER_MANUAL.html` | Detailed printable operating instructions |
| `deliverables/SignalDesk_Quick_Guide.pdf` | One-page, plain-language handover guide |

## Terms in plain English

| Term | Meaning here |
|---|---|
| ML — Machine Learning | Learning text patterns from labelled examples |
| NLP — Natural Language Processing | Software methods for analyzing human language |
| Aspect | A product part or topic, such as battery or screen |
| Sentiment / polarity | Whether the text expresses positive, neutral or negative opinion |
| TF-IDF — Term Frequency–Inverse Document Frequency | A way to turn words into numerical features based on their frequency and distinctiveness |
| SGD — Stochastic Gradient Descent | The optimization method used to fit the review classifier |
| Macro F1 | The average class F1 score; each sentiment class counts equally |
| Precision / recall | How often a predicted class is right / how much of that class the model finds |
| ASIN — Amazon Standard Identification Number | The product identifier used to separate products in the review split |
| API — Application Programming Interface | The request endpoints used by the browser to communicate with the server |
| CSV — Comma-Separated Values | A table stored as text, suitable for spreadsheet imports |
| JSON / JSONL | JavaScript Object Notation / one JSON record per line |
| SQLite / SQL | An embedded database / Structured Query Language used to query it |
| Inference | Applying an already trained model to new records |
| Holdout / data leakage | Examples reserved for testing / test information leaking into training |
| WAL — Write-Ahead Logging | SQLite's transaction log for reliable database updates |

## Verify the software

```sh
.venv/bin/python -m pip install -r scripts/requirements-eval.txt
.venv/bin/python -m pytest tests -q
```

The current regression run passed 112 tests, including launcher regressions. The separate fresh-machine verification downloads a private runtime and exercises dependency repair, data restoration and readiness before the browser-opening callback. Performance figures describe one local process, not concurrent enterprise capacity.

## Current limits

English text only; a single shared workspace; no per-user roles; no image/audio/video analysis; no verified causal diagnosis; no automatic emails or brand sanctions. Public research data keep their original attribution and terms. Private uploads and the live SQLite database are excluded from the portable ZIP and GitHub.
