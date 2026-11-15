# Evaluation and deployment audit — v2

The current engine runs two local trained models. This audit separates their predictive experiments from actual application workload execution and from business-priority policy claims.

## Current real-data workload

`artifacts/metrics_v2_real_corpus.json` records execution of the complete final corpus:

| Item | Measured value |
|---|---:|
| Real reviews accepted and processed | 100,500 |
| Products / ASINs | 2,448 |
| Duplicate rows removed by engine | 0; corpus already globally deduplicated |
| Model inferences | 251,387 |
| Extracted-aspect model inferences | 211,453 |
| Whole-review fallback inferences | 39,934 |
| Decisions directly from learned models | 93.24% |
| Issue groups with negative mentions | 13,431 |
| Source evidence links retained | 137,331 |
| Critical issue groups | 23 |
| Elapsed time | 129.65 seconds |
| Peak process RSS | 631.52 MiB |

Corpus SHA-256: `52b19d06ac487d290bf22b7464249b0cc55cf06f4a8f7649a0a3b315292c0199`.

The measurement includes JSONL parsing, checksum calculation, model initialization, automatic extraction, sparse inference, aggregation and ranking; it excludes result-file serialization. It retains full issue evidence while streaming raw records. The checksum is calculated from the same open file stream used for inference, preventing a concurrently replaced pathname from changing recorded provenance.

This is a single local operational measurement, not an accuracy test or production concurrency SLA. The corpus includes training reviews for the whole-review model. It must not be described as 100,500 independently held-out reviews.

An earlier permissive hazard-word implementation produced many false positives such as CD burning, headphone burn-in, camera photography of fire and product names. That implementation was replaced with explicit incident-phrase matching and contextual denial/hypothetical guards. The interim workload file is explicitly marked superseded. Current hazard cases remain unverified allegations; they may describe old or different products or misuse, so exact product attribution requires human review.

## Aspect polarity experiment

The SemEval-trained TF-IDF/logistic model uses 2,312 training aspect examples after excluding conflict terms and removing one exact train/test sentence overlap. Its official held-out sentences supply 638 non-conflict aspect examples. The classifier's accuracy is .6693 and macro-F1 is .6050.

The benchmark provides gold aspect terms and locations. The model receives the target term and up to eight surrounding tokens on each side. The lexicon baseline uses the same gold context windows. These scores evaluate **conditional aspect polarity**, not automatic extraction or the full deployed pipeline. Deployment instead obtains spans from the electronics taxonomy and clause segmentation, without gold labels.

TF-IDF vocabulary and IDF are fitted on training data only. Fixed hyperparameters were used without a search or formal preregistration. The 21 internal normalized duplicate training texts remain from the official corpus; none crosses the cleaned held-out boundary. There are no normalized exact test duplicates. Near-duplicate/semantic-paraphrase leakage has not been exhaustively audited.

Saved-model predictions reproduce all 638 exported held-out predictions. Recomputed accuracy and macro-F1 match `metrics.json`. The model checksum matches the card. Sentence-level bootstrap resampling keeps all aspects from a sentence together; it measures test-sample variability for the fitted model, not training uncertainty or probability calibration.

The same laptop model achieves restaurant macro-F1 .4617 without restaurant training. Laptop training and restaurant test have zero normalized exact sentence overlap. This is polarity transfer, not business-priority transfer. Broader deployed electronics are also a domain transfer from the laptop training context.

## Whole-review electronics experiment

`artifacts/metrics_review_sentiment.json` and the model card describe the second model:

- Input: review text only. ASIN, rating, brand, date and reviewer ID are excluded from features.
- Weak target: 1–2 stars→negative; 3→neutral; 4–5→positive. These are proxies, not independently annotated linguistic labels.
- Split: fixed GroupShuffleSplit, seed42, with 20% of product groups held out. Training contains 78,049 reviews from 1,958 ASINs; testing contains 22,451 reviews from 490 other ASINs.
- Model: word TF-IDF unigrams/bigrams, then SGD logistic classification with disclosed fixed parameters. Vectorizer and model are fitted only on the training partition. There is no test tuning or refit on held-out products.
- Result: accuracy .8736; macro-F1 .6469. Majority baseline: .8243 and .3012. Neutral F1 is only .3216, so the three-star proxy remains difficult.

The exported split manifest contains all 100,500 records. Product sets are disjoint, and the 22,451 prediction IDs match the test set exactly. Recomputing metrics from the prediction CSV reproduces the saved values. The corpus's global text-deduplication audit supports zero exact normalized train/test text overlap.

The model is deployed only when no taxonomy aspect is found, labelled `general_experience`; aspect contexts retain the distinct SemEval model. Model provenance and decision source are exposed in API output. Probabilities remain uncalibrated and do not represent defect likelihood.

## External priority experiment

The Accessibility Rank source contains 307 author-labelled reviews and 301 normalized unique texts after six duplicate pairs are removed. Duplicate pairs agree on both priority and rating. The project's own seeded stratified five-fold split is used; no reproduction of the authors' split is claimed.

Each vectorizer/classifier is fitted within its training fold. All 301 unique reviews receive one out-of-fold prediction. Ranking uses expected ordinal class value with Low=0, Medium=1, High=2 and linear gain. Each held-out fold is a separate ranking pool; NDCG@10 values are then averaged. Tie-aware library behavior is used for constant majority scores and rating ties. Fold standard deviation is descriptive, not a confidence interval.

Independently recomputed mean text NDCG@10 is .8078341634713853, matching the saved output. Text macro-F1 is .5417. The rating baseline performs better at .6785 macro-F1 and .8868 NDCG@10. These adverse results are retained. The provenance does not establish independence between author priority labels and ratings; that relationship needs further study.

This is a separate accessibility-review experiment, not the deployed electronics policy score or an independently labelled enterprise backlog. It does not validate enterprise business-priority transfer.

## Policy, behavior and claim boundaries

The six-factor business score and safety floor are disclosed heuristics. Every score decomposes into contributions plus the explicit safety adjustment. Metadata completeness is not evidence truth. Fictional examples and weight perturbations test behavior and local robustness; they are not priority ground truth.

Current engine regressions cover deployed inference, separate model routing, cache reuse, batching, streaming, exact evidence counts, explicit denials, mixed aspects, incident phrases and real-corpus metaphor failures. They do not establish population-level extraction accuracy. The historical test count and synthetic timings inside `metrics.json` describe v1; current v2 workload results and current tests are separate.

Implemented: real-corpus ingestion compatibility, automatic electronics taxonomy extraction, two deployed learned polarity models, explicit semantic guards, exact per-product aggregation, traceable explanations and measured full-corpus execution.

Not established: independent gold end-to-end aspect-extraction accuracy, calibrated truth probabilities, causal root causes, predicted revenue loss, learned/validated enterprise priorities or a production SLA. No trained image/audio/video understanding or automatic brand delisting is performed. Independent enterprise issue annotation, multiple expert raters, agreement analysis and a held-out priority-ranking test remain necessary for those claims.
