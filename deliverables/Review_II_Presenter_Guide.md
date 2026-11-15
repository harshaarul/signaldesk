# Review II presenter guide

## One-minute project explanation

An enterprise sells laptops from several brands. It receives many customer reviews and support tickets. A manager can see that customers are unhappy, but may not know whether a battery issue, charging issue or cosmetic complaint deserves attention first. This project groups related reports, applies an explicit priority policy, and shows the feedback and factor contributions behind every rank. The manager can then investigate an issue, assign responsibility and export a report for the brand.

The current application processes 100,500 real historical Amazon Electronics reviews across 2,448 products. It deploys two trained text classifiers: one for detected aspects and another for general review sentiment. It includes ingestion, pagination, ranking, evidence tracing, brand exports and a persistent action workflow. A separate human-labeled accessibility benchmark evaluates app-review priorities. Independent enterprise issue-priority labels and a pilot remain necessary to validate the six-factor policy.

## Tamil-English explanation

“Oru enterprise-la different brands-oda laptops sell panraanga. Reviews and support tickets neraya varum. Manager-ku laptop domain expertise illama irukkalaam. Appo negative review irukku-nu therinjadhu mattum podhaadhu. Endha issue first investigate pannanum, adhukku enna evidence irukku-nu theriyanum.

Namma system related complaints-a group pannum. Severity, complaint frequency, recent trend, negative sentiment, evidence completeness and customer reach base panni priority score calculate pannum. Ovvoru score-kum contribution and original feedback visible-a irukkum. Manager verify pannitu brand report export pannalaam, owner assign pannalaam, action track pannalaam.

Ippo application-la 100,500 real historical Amazon Electronics reviews irukku, 2,448 products cover panrom. Rendu trained text models use panrom: aspect sentiment-ku SemEval model, aspect identify aagala-na whole-review sentiment-ku electronics model. Review model-ku star ratings weak labels-aa use pannirukkom; unseen products-la test pannirukkom. Idhu namma enterprise-oda private data illa; historical public data. Priority score policy-based. Independent priority validation and multimodal work next research steps.”

## Presentation pacing: approximately 12 minutes

1. **Slides 1-2, 30 seconds:** name, title, guide and outline.
2. **Slides 3-6, 2 minutes:** laptop example, three existing research questions, problem and objectives.
3. **Slides 7-9, 90 seconds:** implemented system boundary and native architecture diagram.
4. **Slides 10-13, 3 minutes:** ingestion, issue extraction, formula and evidence workflow. Explain the weight choice and safety rule clearly.
5. **Slides 14-17, 3 minutes:** show implementation, separate real benchmark results from scenario behavior, explain limitations in the metrics.
6. **Slides 18-22, 2 minutes:** remaining work, genuine approval/paper status and references.

Use the speaker notes embedded in PowerPoint for the detailed explanation of each slide. Spend most of the review on algorithms, results and interpretation.

## Live demonstration sequence

1. Double-click Start_Project.command, or run ./run.sh from the project folder. Open http://127.0.0.1:8765 and keep the terminal open.
2. Select the default Amazon Electronics 100,000+ real reviews dataset. Open Data sources and identify the historical date range, global exact-text deduplication and source links.
3. Show the overview, then open Issue queue. Explain the global issue count and server pagination. Counts refer to feedback records, not the number of products sold.
4. Open an issue and use the Summary and Evidence tabs. Show score factors, source IDs, model/guard method labels and any physical-incident safety adjustment. A review can describe another product, so catalog attribution needs human checking.
5. Compare it with a lower-severity issue. Explain why severity and policy can change the order even when frequency is larger elsewhere.
6. In Issue queue, use text search, the exact brand dropdown, priority filter and baseline sort. Go to another page and open an issue outside the initial preview. The Export report dialog also has a brand filter.
7. Import the sample CSV if time permits. Show the validation result and deduplication behavior.
8. In the issue drawer, use Record decision to assign an owner, due date, note and status. Save it and open Action tracker to show persistence and the audit trail.
9. Export a brand report. Explain that this creates a local report and does not send an email or remove the brand from a marketplace.
10. Open Model evaluation. Explain review macro-F1 0.647 on 22,451 reviews from unseen products, aspect macro-F1 0.605 given gold spans, and the adverse accessibility rating-baseline result. The complete operational corpus is not an independent accuracy test.

Keep a screenshot and an exported report open as a fallback if the browser needs to restart. Use the default documented real public corpus. The generated scenario remains available for repeatable software and policy checks.

## Likely viva questions and defensible answers

**1. Is this just sentiment analysis?**
Sentiment is one signal. The system aggregates issue evidence, applies explicit priority criteria and connects the resulting rank to a manager workflow. The evaluation must still establish whether those priorities agree with independent reviewers.

**2. Does this already exist?**
Related research and products do exist. Ticket escalation, requirement prioritization, aspect sentiment and multimodal complaint mining are established areas. The project investigates a transparent priority formulation, a consistent evaluation protocol and transfer between contexts. It does not claim to invent prioritization itself.

**3. What are your three research gaps?**
First, priority references use different criteria across contexts, so the rationale needs to be explicit. Second, evaluation combines classification, ranking and robustness inconsistently. Third, evidence about transferring a priority formulation across enterprise contexts remains limited. These are the same research directions carried forward from Review I.

**4. Where did the data come from?**
The default corpus is 100,500 real Amazon 2018 Electronics reviews, globally deduplicated by normalized text, across 2,448 products. It is a historical, product-ordered convenience prefix from 1999–2018 and not a representative current-enterprise sample. SemEval-2014 supplies aspect sentiment annotations; Accessibility Rank supplies separate human priority labels. A private enterprise dataset has not been supplied.

**5. Why not say the data comes directly from an enterprise?**
The ingestion interface supports an enterprise-shaped export. That is an implemented capability. It is different from having obtained and validated a real company dataset, which remains a future study.

**6. How do you choose weights?**
The weights are documented policy choices and sum to one. They express a configurable decision policy, not an empirically optimal or learned business preference. Sensitivity checks explore how rankings change. Independent reviewers and enterprise outcomes are needed to refine them.

**7. Why is a safety report highly ranked?**
A rule flags explicit physical-incident wording and raises the score to at least 95. The report remains unverified and needs human investigation. The additional adjustment is visible, so the explanation accounts for the final score.

**8. Can one false complaint create an alert?**
Yes. The safety rule favors investigation of explicit risk wording. It does not confirm a defect or automatically punish a brand. A manager checks evidence and can record the decision. False positives and abuse resistance need further evaluation.

**9. Is evidence completeness a confidence probability?**
No. It measures the presence of expected record fields. A complete report can still be false, and an incomplete report can still be important. Model confidence and verified facts require separate validation.

**10. Why use TF-IDF models and explicit policies?**
The two trained text models run locally and have reproducible held-out evaluations. Explicit taxonomy and guard rules make extraction and overrides inspectable. The six-factor priority policy remains a separate design choice. Transformers are candidates for future comparison, not assumed improvements.

**11. Are the trained sentiment models used in the dashboard?**
Yes. Detected aspect contexts use the saved SemEval TF-IDF logistic-regression model. Reviews with no detected aspect use a separate electronics TF-IDF SGD logistic classifier. Explicit negation, failure, positive-wording and physical-incident guards can override model predictions and are disclosed in the evidence. The priority score itself is not learned from gold priorities.

**12. What exactly do the sentiment metrics measure?**
The aspect experiment supplies gold aspect terms and reports conditional polarity performance. The review model predicts star-derived weak labels for unseen product groups; neutral means a three-star proxy and has F1 0.322. Neither metric measures complete aspect extraction, severity, enterprise priorities or the truth of a reported defect.

**13. How do you avoid data leakage?**
For SemEval, one exact test-overlapping sentence is removed from training before vectorization; official test records remain unchanged. For the review model, seed 42 splits 1,958 training products from 490 held-out products. Product and normalized-text overlap are zero. Stars provide labels but are excluded from text features. Fixed settings are used without test tuning or a held-out refit.

**14. Where are the gold business-priority labels?**
SemEval contains aspect sentiment labels, not enterprise priority labels. Generated laptop scenarios check whether policy behaves as designed. A separate Accessibility Rank corpus supplies independent human labels for app-review priorities. Its five-fold results are reported separately. Independent reviewers still need to annotate laptop issue priorities to evaluate the deployed policy.

**15. Can synthetic scenarios prove business improvement?**
No. They test software behavior, edge cases and workflow execution. They do not prove reduced losses, improved customer satisfaction, better supplier quality or generalization to a company.

**16. Do you calculate a product defect rate?**
No. A feedback denominator is not a sales denominator. Multiple reviews and selective reporting can bias counts. Confirmed defect rates require reliable units sold and verified incidents.

**17. Does this detect a physical root cause?**
It identifies reported issue categories and supporting language. A physical diagnosis requires investigation, such as inspection or engineering tests. Textual associations are not causal proof.

**18. What does cross-context testing establish?**
A laptop-to-restaurant sentiment test can reveal a domain shift for that task. It does not prove enterprise-priority transfer. A priority transfer study needs comparable independent labels and meaningful business criteria in each context.

**19. Where is multimodal fusion?**
The supplied concept image illustrates a future architecture. Image, audio and video model inference and cross-attention fusion are not implemented in the current text application. They remain optional extensions after a reproducible text baseline and suitable labeled data.

**20. Why is the dashboard acceptable as a research project?**
The dashboard demonstrates the pipeline. The research component is the explicit priority formulation and its evaluation, including baselines, sensitivity, errors and context shift. The interface alone is not the research contribution.

**21. Will the system automatically remove brands?**
No. It supplies evidence for a manager. Any supplier sanction requires human verification and the enterprise's own policy. The application records local actions and exports reports.

**22. Is the project 80% or 90% complete?**
The manual contains both percentages in different sections. Present the module status and functioning evidence instead of inventing a completion percentage. Ask the guide to confirm the applicable assessment expectation before submission.

**23. Has the guide approved this Review II deck?**
Only a genuine current approval email can answer that. The approval slide remains marked pending until such evidence is added. A previous review's approval does not approve this deck.

**24. Has the paper been submitted or published?**
No submission or publication evidence has been supplied. The deck reports the actual research and application status. Do not claim publication from a prepared title, abstract or outline.

## Before presenting

- Read the formula and reproduce one score by hand from its factors.
- Run the demo once from a fresh terminal and confirm the exported report opens.
- Check the metric definitions and limitations on the results slides.
- Replace the guide approval status only with a genuine current approval screenshot.
- Update the paper-status slide only when a real manuscript/submission status changes.
- Confirm the review-specific implementation expectation with the guide.
- Keep the original Review I title and student/guide details consistent across files.
- Bring the implementation report, presentation, runnable source and metrics artifacts.

**25. Why does the rating baseline beat the text classifier?**
The independent accessibility experiment shows that the simple rating rule achieves stronger macro-F1 and NDCG@10 than this TF-IDF classifier. Rating captures a useful signal in that dataset. We report that adverse result and do not claim the trained text model is the winner. This motivates stronger baselines, careful label analysis and improved models.

## Real-data interpretation to keep explicit

- The 100,500-record corpus is an operational workload, including training records for the review model. Only the separate 22,451-review split is held out for its reported metric.
- Issue groups are candidate patterns. A single review may support multiple groups and may compare another product or brand. Catalog grouping does not prove attribution.
- Historical reviews do not establish current defect incidence. No sales denominator or revenue loss is fabricated.
- Whole-review class probabilities and evidence completeness are not defect-confidence probabilities.
- Use `artifacts/metrics_v2_real_corpus.json` for the current engine run. Earlier 10k/50k rule-pipeline timings describe an older implementation.
