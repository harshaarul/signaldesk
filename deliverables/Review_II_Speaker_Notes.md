# Review II slide-by-slide speaker notes

## Slide 1

Introduce the project with the laptop complaint example. The submitted title and guide details are retained from Review I. The current local research application processes 100,500 globally distinct historical Amazon Electronics reviews using trained sentiment models and a transparent priority policy. The supplied concept image describes longer-term multimodal directions, which are not claimed as implemented.

## Slide 2

The order follows the CSI4901 Review II presentation requirements. Explain context briefly, then focus on algorithms, the implemented application and measured results.

## Slide 3

Use the user’s example: a marketplace sells laptops from several brands. Repeated battery complaints should be investigated alongside other issues. Managers may lack product-domain expertise, so a ranked and traceable queue helps them decide where to investigate first. A complaint is evidence of a reported experience, not proof of a confirmed defect.

## Slide 4

These are research gaps framed as questions, not assertions that existing products or studies lack prioritization. Research already addresses feature requests and ticket escalation. The contribution under investigation is a reproducible priority rationale, a consistent evaluation protocol and evidence about transfer across contexts. Sources are listed on the final reference slides.

## Slide 5

Explain the difference between identifying negative feedback and deciding what to investigate. A large number of mild complaints can compete with fewer severe reports. We must avoid describing this as a wholly new problem or claiming a universal priority model.

## Slide 6

Objective 1 is the implemented hybrid text-analysis pipeline. Objective 2 is the transparent policy score. Objective 3 covers classification, ranking, sensitivity and evidence tracing. Objective 4 requires further independent and enterprise-context validation. Application functionality alone does not prove generalization.

## Slide 7

The application is a local decision-support workbench. The default corpus contains 100,500 globally unique normalized historical electronics review texts across 2,448 products. It accepts enterprise-shaped CSV records and creates a ranked issue queue. Public data, independent benchmarks and generated test fixtures retain their own provenance. No automated delisting or external messages occur.

## Slide 8

Every box and arrow in this diagram is editable in PowerPoint. The local browser calls a Python service, which stores records and workflow events in SQLite. The engine groups text issues and computes transparent factors. The evaluation pipeline uses separate data provenance and exports reproducible metrics. Dashed or future multimodal processing is omitted from the implemented path.

## Slide 9

Modules map to implemented code and reproducible evidence. Two trained text sentiment models are deployed. Aspect detection and the six-factor business priority score remain explicit policies. Multimodal fusion remains future work.

## Slide 10

Describe schema validation and deduplication as implementation mechanisms, not a claim of production data governance. A real enterprise integration will require access control, retention rules and independent privacy review. Records retain provenance so benchmark sentences cannot be confused with real customers.

## Slide 11

The deployed pipeline uses a taxonomy to detect aspect spans and the saved SemEval-trained TF-IDF logistic-regression model for aspect sentiment. When no aspect is found, a separate electronics whole-review TF-IDF classifier supplies general-experience sentiment. It trains on 78,049 reviews using star-derived weak labels and holds out 490 products. Explicit negation, failure, positive-wording and physical-incident guards are disclosed. Both model class scores are uncalibrated. Aspect detection is not a trained extraction model, and sentiment accuracy is not priority accuracy.

## Slide 12

All factors are normalized to 0–1. The score is 100 times the weighted sum. Severity uses category policy and impact cues. Frequency divides negative deduplicated issue records by product feedback. Trend uses adjacent 14-day windows and is zero when coverage is insufficient. Completeness measures metadata presence, not truth probability. Reach uses distinct identified customers. Physical-incident wording sets score=max(base,95); the exact adjustment is separately shown. Critical means safety or score≥85; high≥65; medium≥40; low<40. This is a native editable Office Math equation. Source: engine/pipeline.py and engine/README.md.

## Slide 13

The manager can inspect original reports and factor contributions before making an operational decision. Reports are exports for review. No email is sent and no brand is automatically removed. The audit workflow records decisions, not a guarantee that an issue is resolved.

## Slide 14

The default is real public data: 100,500 globally unique normalized review texts across 2,448 catalog products. Product titles cover all records; source brands cover 99.9632%. The corpus is a deterministic convenience prefix, not a random or representative sample and not laptop-only. Reviews span 13 June 1999 to 11 May 2018. The engine produces 13,431 issue candidates with 137,331 evidence links. Paginated issues and review search, evidence detail, local ownership/status, audit history and brand reports are implemented. Catalog attribution is not verified: a review may describe another product. Scores and safety language require human review. This is an operational workload, not 100,500 held-out predictions. Source: data/public/amazon_100k/provenance.json and artifacts/metrics_v2_real_corpus.json.

## Slide 15

Two trained models run in the application. The aspect model learns from 2,312 nonconflict laptop aspects after one exact test-overlapping sentence is removed from training. Official test data remain unchanged: 638 nonconflict gold aspects. TF-IDF logistic macro-F1 is 0.605; lexical rules on gold-aspect windows score 0.4805. The frozen laptop model scores 0.4617 on 1,120 restaurant aspects. The review fallback model trains on 78,049 reviews across 1,958 products; 22,451 reviews from 490 different products are held out, seed 42. No product or normalized text overlap exists. Stars 1–2 yield negative, 3 neutral, 4–5 positive weak labels. Only review text is a feature. Accuracy is 87.36%, macro-F1 0.647; neutral F1 0.322 exposes an important weakness. No hyperparameter search or refit on held-out products. The full operational corpus includes review-model training data, so it is not an independent evaluation set. Sources: artifacts/metrics.json and artifacts/metrics_review_sentiment.json.

## Slide 16

Original author dataset: 307 human-labeled app-accessibility reviews. Six duplicate pairs are removed to obtain 301 unique normalized texts before stratified five-fold evaluation. Accuracy: majority 63.79%, rating rule 78.07%, text model 70.10%. Macro-F1: 0.2596, 0.6785, 0.5417. NDCG@10 mean over held-out fold pools: 0.2678, 0.8868, 0.8078. Linear relevance Low=0 Medium=1 High=2. Rating wins, so the text classifier is not claimed as best. No statistical superiority claim. This separate priority classifier is not the deployed six-factor policy. Sources: https://doi.org/10.1007/s10664-025-10677-3 ; https://zenodo.org/records/14890324 ; artifacts/metrics.json.

## Slide 17

Measured from the exact final source checksum: 52b19d06ac487d290bf22b7464249b0cc55cf06f4a8f7649a0a3b315292c0199. The run parses and hashes JSONL, initializes cached models, extracts taxonomy contexts, performs sparse batch inference, aggregates and ranks. Runtime 129.650s; peak process RSS 631.52 MiB. Output serialization and API/SQLite persistence are excluded. Direct model decisions account for 93.24%; explicit guards account for the rest. The 23 critical groups are reported allegations, not verified incidents. A single review may contribute to several groups. The final combined suite passes 106 checks. Separately, the full application imports, analyzes and saves all 100,500 reviews in 142.210 seconds, with 137,331 persisted evidence links. This includes SQLite storage, unlike the engine-only timing. Full source-text and issue-pagination verification is recorded in artifacts/real_application_verification.json. The earlier seven-issue synthetic sensitivity run varied six weights by ±20%, minimum Spearman 0.9643; this does not establish robustness across the entire real corpus. Source: artifacts/metrics_v2_real_corpus.json. No concurrency or production-capacity claim.

## Slide 18

The local application and two text classifiers are implemented. Remaining research includes independent priorities, better aspect extraction and attribution, neutral sentiment improvement, calibration and enterprise outcomes. The manual mentions 80% in slide guidance and 90% in the assessment table. Present module status and evidence; no completion percentage is invented.

## Slide 19

No current guide approval evidence has been supplied. Replace this status with a genuine current approval screenshot only after receipt. No fabricated correspondence or reuse of a prior approval as if current.

## Slide 20

Report verified progress only. Code, public-data analysis, benchmark experiments and source review can support a manuscript. No submission, acceptance or publication is asserted. Retain weak-label limitations, the adverse rating-baseline result and the absence of gold enterprise priorities.

## Slide 21

[1] https://aclanthology.org/S14-2004/
[2] https://doi.org/10.1007/s10664-025-10677-3 ; dataset https://zenodo.org/records/14890324 (CC BY 4.0).
[3] https://doi.org/10.1109/ACCESS.2026.3686335
[4] https://doi.org/10.1371/journal.pone.0283838
Full provenance, mirrors and license notes accompany the data. Research checked 23 October 2026.

## Slide 22

[5] https://aclanthology.org/D19-1018/ ; https://mcauleylab.ucsd.edu/public_datasets/data/amazon_v2/index.html
[6] https://arxiv.org/abs/2010.13684 (author preprint 2020, conference 2018).
[7] https://doi.org/10.1145/3664647.3681703
[8] https://proceedings.mlr.press/v70/guo17a.html
The CSI4901 Manual Version 3 and supplied Review I files determine order, identity and retained scope. No multimodal implementation or blanket commercial-data permission is claimed.
