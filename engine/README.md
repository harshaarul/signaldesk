# SignalDesk analysis engine v2

`engine.pipeline.analyze(records, config=None, *, progress_callback=None)` runs local machine learning on automatically extracted electronics feedback. It accepts a list or generator of record dictionaries and returns JSON-serializable `summary`, `issues`, `records`, `config`, `warnings` and `limitations` under schema `signaldesk.analysis.v2`.

## Deployed NLP

1. Validate and normalize records; suppress repeated IDs and normalized exact text within a product.
2. Segment sentences and contrasting predicates. Match an electronics taxonomy covering battery, charging, thermal behavior, display, input, performance, connectivity, audio, build quality, delivery, support, pricing, camera, storage, navigation, setup and software. Generic durability is suppressed when a specific component already identifies the same failure.
3. For detected aspects, construct a target-term context from up to eight tokens on each side and run the **SemEval-trained TF-IDF/logistic-regression classifier**. No gold aspect terms or labels are supplied during deployment.
4. When no aspect is found, run a separate **electronics whole-review TF-IDF/SGD-logistic classifier** and label the result `general_experience`. This model uses weak star-derived training labels and the complete review text.
5. Apply disclosed guards for explicit malfunctions, explicit negation and physical-incident phrases. Preserve the raw model prediction, uncalibrated probabilities and final decision source in evidence.
6. Aggregate once per record/product/aspect, score issues transparently and preserve traceable source evidence.

Models are loaded once per artifact version and reused. Sparse inference is batched; the default input chunk is 1,024 rows. The engine uses no remote AI API. Model/runtime dependencies are pinned in `scripts/requirements-eval.txt`. Missing models fail with a clear training instruction; there is no silent fallback to rules. `sentiment_backend='rules'` is an explicit comparison mode only.

The model provenance is returned separately as `config.model_metadata` for aspect polarity and `config.review_model_metadata` for the whole-review fallback. Both contain model hashes, training information, evaluation boundaries and probability caveats. Decision methods include `tfidf_logistic_regression`, `electronics_review_tfidf`, `explicit_failure_guard`, `explicit_negation_guard`, `explicit_positive_guard` and `safety_rule`.

## Physical incident escalation

A safety floor requires a positive incident phrase, such as a charger emitting smoke, a battery catching fire, a battery swelling, melted electrical parts, or a reported skin burn/electric shock. Isolated words such as “fire,” “burn,” “bulge,” and “explosion” are insufficient. Regression tests cover camera photography of fire, CD burning, headphone burn-in, Koss Spark Plugs, explosion of color, keyboard contour descriptions, Fire TV, battery-drain metaphors, hypotheticals and explicit denials.

Even a matched incident remains an allegation. The reviewer must verify the affected model and circumstances because a review may mention a different product, an old item or misuse. This is triage support; it does not certify a defect or autonomously restrict a brand.

## Record and output contract

Required: `text`, a nonempty string. Recommended: `id`, `product_id`, `product_name`, `brand`, `source`, `created_at` as ISO 8601, and `customer_id`. Extra input metadata is retained when processed records are requested. Attachments are counted as metadata; no image/audio/video inference occurs. Ratings are not used as deployed inference features or business-priority factors.

Missing IDs receive stable row IDs. Missing product IDs use `unassigned`. Invalid dates are excluded from trend calculations and reported. Duplicate rows remain visible through `analysis.duplicate_of` when `include_records=True`. Matching normalized text can collapse independently identical feedback, so imports need provenance review.

Each record counts once per aspect. Positive and neutral aspect mentions remain evidence; only aspects with negative mentions enter the issue queue. A complaint is a classifier/guard result, not a verified defect. Stable issue IDs are `product_id:aspect`.

Key configuration options:

| Option | Default | Purpose |
|---|---|---|
| `sentiment_backend` | `hybrid_tfidf` | Deployed model inference; explicit `rules` comparison available |
| `batch_size` | 1024 | Input chunk size, permitted 1–8192 |
| `include_records` | true | Set false when the backend already stores original records |
| `evidence_limit` | null | Retain all evidence; an optional positive limit samples evidence while exact aggregate counters remain unchanged |
| `trend_window_days` | 14 | Adjacent temporal windows, allowed 1–365 |
| `weights` | table below | Override factor weights; automatically normalized |

`progress_callback` receives dictionaries with `stage`, `processed` and `total`. For a generator, total is null. The backend uses `include_records=False` and persists full evidence in paginated SQLite. Evidence includes `sentiment_methods`, `model_prediction`, `uncalibrated_class_probabilities`, `aspect_terms` and `aspect_detection_methods`; probabilities are not calibrated evidence truth.

## Priority formulation

Base score = `100 × sum(normalized_weight × factor_value)`.

| Factor | Weight | Value |
|---|---:|---|
| Severity | .30 | Disclosed aspect severity prior; explicit unusable/dead/data-loss cues raise it to at least .85; matched safety incidents set it to 1 |
| Frequency | .25 | Unique negative aspect records / unique product feedback; feedback prevalence, not failure incidence |
| Trend | .10 | `max(0,(recent−previous)/max(1,recent+previous))` across adjacent windows ending at the latest dataset timestamp; zero without sufficient product observation span |
| Negative sentiment | .10 | Negative aspect records / all records mentioning the aspect |
| Evidence completeness | .15 | Fraction of text, valid date, customer ID, source and product ID available; metadata coverage, not probability |
| Customer reach | .10 | Distinct identified complaining customers / identified customers in the product's observed feedback |

For matched safety incidents, final score is `max(base_score, 95)`; the adjustment is disclosed separately. Critical: safety or score≥85; high:≥65; medium:≥40; low:<40. These severity priors, weights and thresholds are explicit policy choices. They are not a learned or independently validated business-priority target.

Every issue provides exact factor contributions, numerator/denominator counts, sentiment counts, source snippets, dates, baseline ranks and a recommended investigation step. No causal diagnosis, revenue-loss forecast, external messaging or automatic delisting is performed.

## Reproduce and interpret

See `scripts/README.md`. The portable runner installs pinned packages and trains both models. Use `scripts/evaluate_deployment_v2.py` for the actual complete 100,500-review workload; results include corpus/model hashes, measured runtime, peak RSS and model-vs-guard decision counts.

Keep these evaluations distinct:

- **Aspect polarity:** SemEval gold-aspect contexts, 638 held-out terms, macro-F1 .6050. This is conditional polarity accuracy, not end-to-end extraction accuracy.
- **Whole-review polarity:** fixed held-out product groups, 22,451 reviews from 490 ASINs, weak star-derived labels; accuracy .8736 and macro-F1 .6469. Neutral F1 .3216 remains limited. Training uses 78,049 reviews from 1,958 other ASINs.
- **External priority:** a separate accessibility-review classifier and ranking experiment; its rating baseline outperforms the text model. It does not validate laptop/electronics issue priority.
- **Real workload:** the application processes all 100,500 real reviews; this includes the whole-review model's training records and is an operational execution measurement, not an independent 100,500-review accuracy test.
- **Functional tests and scenarios:** validate deterministic behavior, safety-language handling, batching, deduplication, evidence accounting and score decomposition. They do not supply expert priority ground truth.

Independent enterprise priority annotation, expert agreement, temporal validation and end-to-end aspect-extraction evaluation remain necessary before claiming business-priority accuracy. See `engine/EVALUATION_AUDIT.md` for the detailed claim boundaries.
