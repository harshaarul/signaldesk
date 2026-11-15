# Safe candidate training

For normal use, run `./Train_Project.command --check` and optionally `./Train_Project.command`. This creates separate candidate models and a before/after report without replacing the active models. A repeated same-data run is for reproducibility and is not expected to improve metrics. No training is required for startup or deployment.

# Legacy full evaluation (overwrites active artifacts)

# Reproduce the evaluation

The deployed v2 analysis engine uses two locally trained TF-IDF models through scikit-learn. The HTTP server itself uses Python's standard library. The application runtime dependencies are pinned in the root `requirements.txt` and installed by `Setup_Project.command`. The evaluation environment additionally requires the test packages pinned in `scripts/requirements-eval.txt`.

Use Python **3.9–3.12**. The saved experiment ran on Python 3.9.6, macOS ARM64. These numerical package versions are pinned to that experiment, rather than the newest releases. The shell runner uses project-relative paths and works on macOS or Linux/WSL; native Windows has not been validated because the performance measurement uses the Unix `resource` module.

## First run

From the project root:

```sh
./scripts/run_evaluation.sh --setup
```

This creates `.venv-eval`, installs the pinned model and evaluation packages, trains both local polarity models, regenerates the fictional demonstration and runs the conditional sentiment and external-priority evaluations. To measure the actual 100,500-review deployment workload afterward, run `.venv-eval/bin/python scripts/evaluate_deployment_v2.py`. Package installation requires internet access. Subsequent evaluation uses the locally included datasets and does not call an external AI service.

To choose a compatible interpreter:

```sh
EVAL_PYTHON=/path/to/python3.11 ./scripts/run_evaluation.sh --setup
```

## Existing environment

```sh
./scripts/run_evaluation.sh --check
./scripts/run_evaluation.sh
```

The runner prefers `.venv-eval`, then `.venv`, then `python3`; `EVAL_PYTHON` overrides this selection. `--check` validates imports and required dataset files without changing results. `--help` lists options. `--skip-performance` runs the predictive benchmarks and tests without the 10k/50k timing workloads; that run will save an empty performance section.

A full rerun overwrites the generated demo, metrics, prediction exports and locally trained sentiment artifacts. Timing and model-file checksum can change between environments and runs. Fixed seeds and pinned versions make the predictive procedure reproducible; bit-for-bit model persistence across operating systems is not promised.

## Direct commands

With an existing compatible environment:

```sh
.venv/bin/python -c "from scripts.evaluate import sentiment_benchmark; sentiment_benchmark()"
.venv/bin/python scripts/train_review_sentiment.py
.venv/bin/python scripts/generate_demo.py
.venv/bin/python -m pytest -q tests/test_engine.py
.venv/bin/python scripts/evaluate.py
```

The real-corpus workload requires `data/public/amazon_100k/normalized_reviews.jsonl`. The deployed model inference does not need gold aspect terms or sentiment labels.

The main results are written to:

- `artifacts/metrics_v2_real_corpus.json`: actual full-corpus v2 workload, inference-source counts, runtime, memory and source/model hashes.
- `artifacts/metrics_review_sentiment.json`: electronics whole-review classifier evaluated on held-out ASINs against weak star-derived labels.
- `artifacts/model_review_sentiment.joblib`: deployed whole-review fallback classifier.
- `artifacts/metrics.json`: full benchmark metrics, confusion matrices, sensitivity and performance.
- `artifacts/evaluation_summary.json`: compact results.
- `artifacts/evaluation_sentiment_predictions.csv`: held-out laptop aspect-polarity predictions.
- `artifacts/evaluation_priority_predictions.json`: external priority out-of-fold predictions.
- `artifacts/model_sentiment.joblib` and `model_sentiment_card.json`: the deployed aspect-context classifier and its conditional benchmark details.

The public datasets must be present under `data/public/`. The runner checks their presence and does not silently fetch replacement data. Provenance and licensing notes accompany each dataset.

## Interpret results correctly

The sentiment experiment receives **gold aspect terms and their locations**, so it tests polarity classification, not automatic aspect extraction. The lexicon baseline uses the same gold-aspect windows; it is not an end-to-end accuracy measurement of the dashboard.

The Accessibility Rank experiment evaluates a separate text classifier against author-provided app-accessibility priorities. Its NDCG is computed within each held-out fold and then averaged. It does not validate the dashboard's laptop issue-ranking policy. The rating baseline currently outperforms the text classifier, and this finding is retained.

Fictional scenarios test software behavior and score sensitivity. They are not independent priority labels. The older timing section in `metrics.json` is a historical synthetic workload. Current real-corpus timing is in `metrics_v2_real_corpus.json`; it describes one local process and does not establish a production concurrency SLA.

See `engine/README.md` for the scoring contract and `engine/EVALUATION_AUDIT.md` for the methodological audit.

The whole-review classifier is a distinct experiment: training uses 78,049 reviews from 1,958 ASINs and testing uses 22,451 reviews from 490 different ASINs. Labels derive from star ratings and are weak proxies, not independent linguistic annotation. The full 100,500-review application workload includes training records; it must not be described as an independent 100,500-review accuracy test.
