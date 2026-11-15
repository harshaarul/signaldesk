# Review II research findings

Research date: 23 October 2026. Purpose: select an implementable, testable capstone scope. Recommendations below are project design choices and inferences, not claims of novel algorithms or established business outcomes.

## Recommended project scope

Build an **Evidence-Aware Customer Issue Prioritization and Decision Support System** for an enterprise selling laptop products. Reviews and support tickets become product/aspect issue groups; each issue has a transparent priority breakdown, original supporting records, uncertainty indicators, and a manager-controlled action record. Keep the title used in the approved proposal if needed, while labeling the implemented subset precisely.

For Review II, complete the text pipeline and the enterprise workflow. Represent images, audio, and video as typed evidence attachments unless the implementation actually analyses them. Do not present the aspirational cross-attention architecture in the supplied image as an already-trained model. A user-written transcript is text evidence; it is not a successful speech-recognition evaluation.

Suggested implemented modules: (1) CSV/JSON ingestion and validation; (2) aspect detection and aspect sentiment; (3) duplicate-aware issue grouping; (4) configurable priority scoring; (5) evidence-linked explanation; (6) dashboard, report export, and manager-reviewed action status. Put learned fusion, causal root-cause diagnosis, verified image-defect detection, and fully automated enterprise integrations into remaining work if absent.

## Three research gaps preserved from Review I

The attached Review I presentation explicitly identifies the following gaps. Preserve them in Review II. Explainability is a **design requirement**, as the original presentation states, rather than a replacement fourth gap.

| Review I gap | Review II response | Evidence and claim boundary |
|---|---|---|
| **1. Inconsistent Grounding of Priority Labels** | Publish a reproducible priority rubric, criterion definitions, weights, thresholds, and evidence links. Separate policy-derived labels from independent annotations. | Accessibility Rank uses context-specific usability/accessibility criteria [12]; the 2026 practitioner study reports business value, cost, technical risk and contextual factors [13]. These demonstrate varying rationales; they do not imply all prior work lacks grounding. |
| **2. Limited Consistency in Prioritization Evaluation** | Use one protocol covering predictive performance, ranking quality, robustness and sensitivity; distinguish NLP metrics from priority metrics. | The task-prioritization SLR reports commonly used classification measures [14]. This motivates adding rank measures and robustness checks; it does not prove no previous paper uses them together. |
| **3. Limited Evidence for Enterprise-Context Transfer** | Compare an unchanged model across laptop and restaurant corpora as a first NLP transfer test; plan independent issue-level priority references in both contexts. | Accessibility Rank documents limits of a general method under a specialized context [12]; semiconductor complaint prediction uses a particular B2B order process [15]. A laptop-to-restaurant sentiment test is not evidence of business-priority transfer. |

The wording is a bounded synthesis of the selected literature, not a universal absence claim. Proposed contributions are a transparent priority formulation, shared evaluation protocol, transfer experiment, and an evidence-linked workflow. Source preservation, uncertainty display, supplier draft reports, and manager review make this contribution usable. Textual causes remain hypotheses; no claim of physical root-cause diagnosis or independently verified product safety is warranted.

## Datasets and access

| Dataset | Suitable use | Access and limitations |
|---|---|---|
| **SemEval-2014 Task 4, laptops** | Real labeled aspect extraction and aspect-polarity evaluation. Downloaded official train/gold-test content from mirrors. | 3,045 train sentences / 2,358 aspect annotations; 800 test sentences / 654 annotations, verified from XML. Four labels: positive, negative, neutral, conflict. No product IDs, dates, sales denominator, severity, SLA, or gold priority. The task page describes fair-use collection subject to provider terms; do not treat it as a blanket commercial-data license [1,6]. |
| **SemEval-2014 Task 4, restaurants** | A second context for a genuine frozen-model aspect-polarity transfer test. | Downloaded: 3,041 training sentences / 3,693 aspect annotations; 800 test sentences / 1,134 annotations. Same four polarities. Original split retained. The XML also contains aspect categories, but the derived JSONL is aspect-term focused. Terms/caveats match the laptop corpus [1,6]. |
| **Amazon Reviews 2023, Electronics** | Real-world ingestion, product aggregation, timestamp-based trends, and scale tests after suitable filtering. | Official release includes reviews and metadata; the Electronics category is approximately 43.9 million reviews. A bounded4MiB prefix is now downloaded:5,386 complete records across4,838 products. This convenience sample is sparse, not random/representative, and not laptop-only. Use it for ingestion/scale demonstration, not repeated-product conclusions or quality measurement. Review fields and item metadata require joining by the documented identifier. Public access does not establish a permissive redistribution/commercial license: the inspected publisher card has no explicit license field [7,8]. No gold severity or business-priority labels. Product stock photos are not independent proof of a reported defect. |
| **MAspectX** | Closely related multimodal extension: text/image, aspect sentiment, complaint/concern/praise labels, and cause spans. | Author repository provides sample and image archives; it is a useful extension lead. The inspected repository has no license file, so confirm intended reuse terms. Public samples should not be described as the full training benchmark [5,9]. |
| **Accessibility Rank (2025 author release)** | Independently annotated priority classification and ranking benchmark in a second business context. | Downloaded 307 reviews: High30, Medium81, Low196; 301 unique normalized texts. Six duplicate pairs have consistent labels. Use grouped stratified folds to avoid duplicate leakage. Author Zenodo archive explicitly states CC BY4.0. No supplied train/test split; declare our protocol. This tests app-accessibility priority, not laptop product safety [12,16]. |
| **Enterprise scenario fixtures** | End-to-end workflow demonstrations with known product IDs, dates, sales and due dates; duplicate and safety-rule regression checks. | Label prominently as synthetic/scenario data. Do not call them enterprise-collected data or use their rule-generated labels as independent scientific validation. A true enterprise dataset remains future input unless actually provided. |

Downloaded benchmarks: `data/public/semeval2014/`, `data/public/semeval2014_restaurants/`, and `data/public/accessibility_rank/`. SemEval details follow; the Accessibility Rank README and provenance document its archive and final307-row CSV. Original XML, derived JSONL, source URLs, SHA-256 hashes and retrieval notes are present. Train/test are preserved; JSONL contains one sentence per line with `sentence_id`, `text`, and `aspects` (term, polarity, from, to). The official server returned HTTP 403, so train data came from the davidsbatista GitHub mirror and gold test from the alexcadillon Hugging Face mirror. Mirrors are distribution paths, not substituted scholarly citations.

## Practical algorithm and evaluation plan

1. Start with a reproducible local baseline: a taxonomy/rule extractor plus a supervised TF-IDF classifier trained only on the training data. Report exact extraction and polarity evaluation separately. Where gold aspect terms are supplied to the classifier, say **aspect sentiment given gold spans** rather than end-to-end accuracy.
2. Keep a train-derived validation split for model selection; leave the official test untouched until evaluation. Group splits by sentence to prevent multiple aspects from the same sentence leaking between train and validation. Make handling of the 45 training and 16 test conflict annotations explicit.
3. Evaluate aspect extraction with span-level precision, recall and F1; aspect polarity with macro-F1, accuracy, per-class support and a confusion matrix. Compare with majority-class and simple lexicon baselines where available. Preserve metrics JSON and the run command.
4. Use an explicit policy score for ranking until independently labeled enterprise priorities exist. Show each feature and weight. Mark hand-selected weights as configurable policy, not learned optimal weights. Deduplicate before counts; show growth only when two meaningful date windows exist. Missing sales figures imply no claim about defect rates.
5. Assess laptop priority rules using documented scenarios and sensitivity/ablation checks. Separately evaluate a supervised priority model on the human-labeled Accessibility Rank corpus using grouped stratified cross-validation. Derive ordinal ranking scores from class probabilities and report NDCG@k with its relevance mapping and ties; the reference has three priority levels, not a unique total ordering. This is an external app-priority experiment. Model-generated laptop priorities cannot be their own gold standard.
6. Explanations should be directly computed feature contributions and cited review snippets. Use a named local evidence ID and retain the source. A model score, evidence-quality heuristic and independently verified fact should remain distinct.

For a learned upgrade, SetFitABSA supplies candidate extraction, candidate filtering, and sentiment classification [10]. BERTopic groups semantically similar documents and labels clusters with class-based TF-IDF [11]; this may help discovery, but clusters still need domain review and do not prove a root cause.

## Related reusable projects

| Project | What it can provide | License/access note |
|---|---|---|
| [SetFit](https://github.com/huggingface/setfit) | Few-shot aspect-based sentiment training and inference. | Apache-2.0 code; model/data terms remain separate. |
| [PyABSA](https://github.com/yangheng95/PyABSA) | Established aspect extraction/sentiment workflows and baselines. | MIT code; inspect checkpoint licenses and compatibility. |
| [BERTopic](https://github.com/MaartenGr/BERTopic) | Topic discovery and representative terms. | MIT code; optional embedding downloads. |
| [MAspectX](https://github.com/20118/MAspectX) | Closely related author's dataset samples for multimodal complaint analysis. | No explicit repository license observed; not a drop-in enterprise priority system. |

These are references and potential dependencies, not evidence that their code is implemented in this capstone.

## Verified references

[1] Maria Pontiki, Dimitris Galanis, John Pavlopoulos, Harris Papageorgiou, Ion Androutsopoulos, and Suresh Manandhar. 2014. *SemEval-2014 Task 4: Aspect Based Sentiment Analysis*. SemEval 2014, pp. 27–35. DOI: 10.3115/v1/S14-2004. [ACL paper](https://aclanthology.org/S14-2004/).

[2] Colin Werner, Lloyd Montgomery, Sanja Dodos, Gabriel Tapuc, Diksha Sharma, and Daniela Damian. *How angry are your customers? Sentiment analysis of support tickets that escalate*. AffectRE 2018; author preprint uploaded 2020. DOI: 10.1109/AffectRE.2018.00006. [Author preprint](https://arxiv.org/abs/2010.13684). Distinguish conference year from upload year.

[3] Chuan Guo, Geoff Pleiss, Yu Sun, and Kilian Q. Weinberger. 2017. *On Calibration of Modern Neural Networks*. ICML, PMLR 70, pp. 1321–1330. [Publisher paper](https://proceedings.mlr.press/v70/guo17a.html).

[4] Yiwei Wei, Shaozu Yuan, Ruosong Yang, Lei Shen, Zhangmeizhi Li, Longbiao Wang, and Meng Chen. 2023. *Tackling Modality Heterogeneity with Multi-View Calibration Network for Multimodal Sentiment Detection*. ACL, pp. 5240–5252. DOI: 10.18653/v1/2023.acl-long.287. [ACL paper](https://aclanthology.org/2023.acl-long.287/).

[5] Mamta, Gopendra Vikram Singh, Deepak Raju Kori, and Asif Ekbal. 2024. *Aspect-Based Multimodal Mining: Unveiling Sentiments, Complaints, and Beyond in User-Generated Content*. ACM Multimedia, pp. 6433–6442. DOI: 10.1145/3664647.3681703. [Publisher paper](https://doi.org/10.1145/3664647.3681703).

[6] SemEval-2014 Task 4 organizers. *Data and Tools*. [Official dataset/terms page](https://alt.qcri.org/semeval2014/task4/index.php?id=data-and-tools). Indexed content accessible via search; direct host fetch returned 403 during this run.

[7] Yupeng Hou, Jiacheng Li, Zhankui He, An Yan, Xiusi Chen, and Julian McAuley. 2024. *Bridging Language and Items for Retrieval and Recommendation: Benchmarking LLMs as Semantic Encoders*. arXiv:2403.03952. [Paper](https://arxiv.org/abs/2403.03952); [publisher dataset documentation](https://amazon-reviews-2023.github.io/).

[8] McAuley Lab. *Amazon Reviews 2023 dataset card*. [Publisher Hugging Face repository](https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023/blob/main/README.md).

[9] MAspectX authors. *MAspectX Dataset*. [Author repository](https://github.com/20118/MAspectX).

[10] Hugging Face SetFit maintainers. *SetFit for Aspect Based Sentiment Analysis*. [Official documentation](https://huggingface.co/docs/setfit/how_to/absa).

[11] Maarten Grootendorst. 2022. *BERTopic: Neural topic modeling with a class-based TF-IDF procedure*. arXiv:2203.05794. [Author paper](https://arxiv.org/abs/2203.05794).

[12] Xiaoqi Chai, James Tizard, and Kelly Blincoe. 2025. *Accessibility rank: a machine learning approach for prioritizing accessibility user feedback*. Empirical Software Engineering 30, article 145. DOI: 10.1007/s10664-025-10677-3. [Publisher paper](https://link.springer.com/article/10.1007/s10664-025-10677-3). Author dataset archive: [Zenodo record 14890324](https://zenodo.org/records/14890324). This study uses independently coded priorities for 307 accessibility reviews; it is a potential external priority benchmark, not a laptop-priority ground truth.

[13] M. Albidah, N. Abbadeni, and K. Almutib. 2026. *Prioritizing Feature Requests From App Reviews in Agile Mobile Software Development: A Mixed-Methods Empirical Study of Practitioners’ Perspectives*. IEEE Access 14, pp. 66391–66412. DOI: 10.1109/ACCESS.2026.3686335. [Publisher paper](https://ieeexplore.ieee.org/abstract/document/11491841). Published 22 April 2026; relevant before the current 23 October 2026 review preparation.

[14] Yegor Bugayenko, Ayomide Bakare, Arina Cheverda, Mirko Farina, Artem Kruglov, Yaroslav Plaksin, Witold Pedrycz, and Giancarlo Succi. 2023. *Prioritizing tasks in software development: A systematic literature review*. PLOS ONE 18(4), e0283838. DOI: 10.1371/journal.pone.0283838. [Publisher paper](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0283838).

[15] Patrick Moder and Kai Hoberg. *Predicting complaints in semiconductor order fulfilment with machine learning*. International Journal of Production Research. DOI: 10.1080/00207543.2024.2442548. [Publisher paper](https://www.tandfonline.com/doi/abs/10.1080/00207543.2024.2442548). Online DOI year 2024; final volume 63(13), pp. 4776–4799 (2025). Use one citation convention consistently.

Citation-year check: Review I's airline paper is online 2022 / volume publication 2023, and its semiconductor paper is online 2024 / volume publication 2025. These are date-format differences, not automatically false references. Preserve the DOI when normalizing the final bibliography. Airline source: [Çallı and Çallı, DOI 10.1177/03611981221112096](https://journals.sagepub.com/doi/10.1177/03611981221112096).

[16] Xiaoqi Chai. 2025. *Accessibility Rank: A Machine Learning Approach for Prioritising Accessibility User Feedback*. Author research artifact, version3. Zenodo DOI: 10.5281/zenodo.14890324. [Original record](https://zenodo.org/records/14890324); [machine-readable record](https://zenodo.org/api/records/14890324). Retrieved successfully through the API; archive MD5 verified against record. License metadata: CC BY4.0. Downloaded final307-row CSV, with the original archive retained.

Data quality checks: SemEval aspect offsets match their sentence text (zero invalid spans). The official laptop train/test split contains one normalized exact sentence overlap; the official restaurant split contains one. Preserve the official files, disclose this, and consider a leakage sensitivity result. Laptop-train to restaurant-test has zero exact normalized overlaps. Accessibility Rank's307 labeled rows include six same-label duplicate pairs; group duplicates across folds or deduplicate with a stated protocol.

Amazon sample location: `data/public/amazon_electronics_sample/reviews.jsonl` with provenance and README. No aspect/priority labels or artificial metadata were added; user IDs and image URLs were dropped. The sample is5,386 records; do not imply the full43.9M-review category has been downloaded or analyzed.
