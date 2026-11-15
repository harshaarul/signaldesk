from pathlib import Path
import json
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'deliverables/Review_II_Implementation_Report.docx'
D=Document()
sec=D.sections[0]
sec.page_width=Inches(8.5); sec.page_height=Inches(11)
sec.top_margin=Inches(.75);sec.bottom_margin=Inches(.7);sec.left_margin=Inches(.8);sec.right_margin=Inches(.8)
for name in ['Normal','Title','Subtitle','Heading 1','Heading 2','Heading 3','Caption']:
    st=D.styles[name];st.font.name='Arial';st.font.color.rgb=RGBColor(0,0,0)
for st in D.styles:
    for el in st.element.xpath('.//w:pBdr'):
        el.getparent().remove(el)
D.styles['Caption'].font.size=Pt(9)
D.styles['Caption'].font.bold=False
D.styles['Normal'].font.size=Pt(11)
D.styles['Normal'].paragraph_format.space_after=Pt(8)
D.styles['Normal'].paragraph_format.line_spacing=1.12
D.styles['Heading 1'].font.size=Pt(19)
D.styles['Heading 1'].paragraph_format.space_after=Pt(14)
D.styles['Heading 2'].font.size=Pt(13)
D.styles['Heading 2'].paragraph_format.space_before=Pt(12)
D.styles['Heading 2'].paragraph_format.space_after=Pt(6)
D.styles['Title'].font.size=Pt(24)
D.core_properties.title='Review II Implementation Report: Explainable Enterprise Decision Intelligence'
D.core_properties.author='Harsha A'
D.core_properties.subject='CSI4901 Capstone Project'
footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
r=footer.add_run();r.font.size=Pt(9)
f=OxmlElement('w:fldSimple');f.set(qn('w:instr'),'PAGE');r._r.addnext(f)

def p(t="",style=None):return D.add_paragraph(t,style)
def h(t):D.add_heading(t,1)
def h2(t):D.add_heading(t,2)
def page(t):D.add_page_break();h(t)
def b(t):
    x=p();a,c=t.split(': ',1) if ': ' in t else (t,'');x.add_run(a+(': ' if c else '')).bold=True;x.add_run(c);return x

def tbl(headers,rows,widths=None):
    t=D.add_table(rows=1,cols=len(headers));t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
    vals=[headers]+rows
    if widths:
        for col,w in zip(t.columns,widths):col.width=Inches(w)
    for i,row in enumerate(vals):
        cells=t.rows[0].cells if i==0 else t.add_row().cells
        for j,txt in enumerate(row):
            c=cells[j];c.text=str(txt);c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if widths:c.width=Inches(widths[j])
            pr=c._tc.get_or_add_tcPr();sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'17243B' if i==0 else ('F0F4F6' if i%2==0 else 'FFFFFF'));pr.append(sh)
            margins=OxmlElement('w:tcMar')
            for side in ['top','left','bottom','right']:
                q=OxmlElement('w:'+side);q.set(qn('w:w'),'100');q.set(qn('w:type'),'dxa');margins.append(q)
            pr.append(margins)
            borders=OxmlElement('w:tcBorders')
            for side in ['top','left','bottom','right']:
                q=OxmlElement('w:'+side);q.set(qn('w:val'),'single');q.set(qn('w:sz'),'4');q.set(qn('w:color'),'D9D9D9');borders.append(q)
            pr.append(borders)
            for pa in c.paragraphs:
                pa.paragraph_format.space_after=Pt(2);pa.paragraph_format.line_spacing=1.05
                for r in pa.runs:r.font.size=Pt(10);r.bold=i==0;r.font.color.rgb=RGBColor(255,255,255) if i==0 else RGBColor(0,0,0)
        if i==0:
            repeat=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(repeat)
    p('')
    return t

def eq(t):
    pa=p();pa.alignment=WD_ALIGN_PARAGRAPH.CENTER
    om=OxmlElement('m:oMath');r=OxmlElement('m:r');tt=OxmlElement('m:t');tt.text=t;r.append(tt);om.append(r);pa._p.append(om)
    return pa

# 1 cover
p('CSI4901 CAPSTONE PROJECT').alignment=WD_ALIGN_PARAGRAPH.CENTER
p('REVIEW II IMPLEMENTATION REPORT').alignment=WD_ALIGN_PARAGRAPH.CENTER
p('')
x=p('Explainable Enterprise Decision Intelligence Framework for Business Issue Prioritization from Unstructured Enterprise Data','Title');x.alignment=WD_ALIGN_PARAGRAPH.CENTER
p('')
for t in ['Harsha A','22MID0111','Integrated M.Tech. in Computer Science and Engineering','Specialization in Data Science','School of Computer Science and Engineering (SCOPE)']:
    p(t).alignment=WD_ALIGN_PARAGRAPH.CENTER
p('')
for t in ['Under the guidance of','Dr. Srihari Mandava','Assistant Professor Sr. Grade 1','School of Computer Science and Engineering (SCOPE)']:
    p(t).alignment=WD_ALIGN_PARAGRAPH.CENTER
p('')
p('23 October 2026').alignment=WD_ALIGN_PARAGRAPH.CENTER

# 2
page('Abstract and implemented scope')
p('Enterprises receive unstructured feedback through reviews and support tickets, but a negative sentiment label does not by itself determine which product issue deserves attention first. This project develops a local decision-support application that groups reported issues, applies an explicit priority policy and links the resulting rank to supporting feedback. It addresses the priority-formulation, evaluation-consistency and context-transfer questions introduced in Review I.')
p('The implementation accepts structured exports of unstructured text, validates and deduplicates records, detects electronics issue categories and applies two trained sentiment models, calculates a six-factor policy score and presents an evidence-linked dashboard. An explicit physical-incident wording rule raises the review priority of potentially serious reports. The manager retains responsibility for investigation and action. The workflow supports local ownership/status records and a brand report export.')
p('The default application processes 100,500 real historical Amazon Electronics reviews across 2,448 products. A whole-review sentiment model trains on 78,049 reviews using star-derived weak labels, with 22,451 reviews from unseen products held out. A separate SemEval-trained aspect sentiment model is also deployed. Independent app-accessibility labels support a separate priority experiment. Sentiment performance, software checks and policy behavior do not establish enterprise issue-priority accuracy or business outcomes.')
p('The text pipeline and local workflow are implemented. Independent laptop-priority annotation, enterprise validation, production integration and learned multimodal inference remain further work. The evaluation section reports measured results and their scope rather than an arbitrary completion percentage.')
h2('Document map')
p('Sections cover the problem and objectives, related work and datasets, architecture, ingestion and extraction, priority formulation, evidence workflow, experimental design, measured results, implementation status, remaining work, reproducibility and references.')

# 3
page('1. Problem, questions and objectives')
h2('1.1 Enterprise use case')
p('A marketplace sells laptops from several brands. Repeated reports about battery charging, thermal behavior or display quality arrive beside delivery and cosmetic complaints. Managers may lack detailed product expertise. They need a ranked investigation queue with a defensible reason and traceable evidence, while the brand needs a clear issue report and a request for verification or corrective action.')
h2('1.2 Research questions retained from Review I')
b('RQ1: How can business priority be formulated and grounded transparently for issues identified in unstructured enterprise feedback?')
b('RQ2: How can automated prioritization be evaluated consistently through predictive quality, ranking behavior and robustness?')
b('RQ3: To what extent do a priority formulation and its performance transfer across heterogeneous feedback contexts?')
h2('1.3 Objectives')
p('The project aims to extract issue-level representations, define a reproducible priority rubric, compute explainable scores, evaluate against simple baselines and investigate behavior across contexts. The current implementation establishes an inspectable baseline for these experiments. The dashboard is a delivery mechanism for that analysis, rather than the entire research contribution.')
h2('1.4 Decision boundary')
p('The system flags reported problems for human investigation. It does not establish physical root cause, confirm a defect rate, certify a brand as safe, send external messages or automatically remove a supplier. A high priority score expresses the configured policy applied to the available reports.')

# 4
page('2. Related work and data provenance')
p('Aspect-based sentiment analysis identifies an opinion target and its polarity. SemEval-2014 provides labeled laptop and restaurant feedback for this task [1]. Support-ticket research already relates sentiment to escalations [2]. MAspectX studies multimodal aspects, complaints and causes [3]. Consequently, sentiment analysis, escalation and multimodal complaint mining are prior work, and the project does not claim to originate those tasks.')
p('The three questions carried forward concern transparent grounding of priority references, consistent evaluation and transfer evidence. The proposed six-factor score is a design baseline to investigate these questions. Priority studies use context-specific labels [11]. The proposed weights are design choices rather than a universal business policy. Calibration research also motivates keeping heuristic evidence completeness separate from probability of correctness [4].')
tbl(['Dataset','Size / train split','Test split / evaluation'],[['SemEval laptops','3,045 / 2,358','800 / 654'],['SemEval restaurants','3,041 / 3,693','800 / 1,134'],['Accessibility Rank','307 labeled reviews','301 unique texts after deduplication'],['Amazon 2018 Electronics','100,500 real reviews','2,448 products, historical convenience sample'],['Enterprise scenario fixtures','180 rows / 172 unique','7 issues across 3 fictional products']],[2.6,2.1,2.2])
p('In the table, SemEval counts are sentences / aspect annotations. SemEval has positive, negative, neutral and conflict annotations. It does not supply sales, real product IDs, severity, SLA or gold business-priority labels. The original train/gold-test content was downloaded from recorded public mirrors after the official host returned HTTP 403. Local provenance files preserve source URLs, retrieval date and SHA-256 hashes. The official task describes collection under fair use and provider terms, so a blanket commercial redistribution license is not assumed [5].')
p('The default corpus contains 100,500 globally unique normalized texts sampled from Amazon 2018 Electronics 5-core [6]. Reviews date from 13 June 1999 to 11 May 2018. Product metadata supplies titles for all records and brands for 99.9632%. This historical convenience prefix is neither laptop-only nor representative, and has no gold issue-priority labels. Global deduplication removes copied variant reviews and independently identical short texts. Accessibility Rank contributes 301 unique human-labeled reviews under CC BY 4.0 [11]. No blanket commercial license is assumed for Amazon text.')

# 5
page('3. System architecture and module design')
p('The browser dashboard communicates with a local Python service. SQLite persists source records, issue summaries, full evidence, jobs and workflow history. Server-side pagination keeps the analyst interface responsive without loading every issue into the browser. Two saved text classifiers run locally; no hosted model or paid inference API is required. Separate benchmark artifacts document the evaluation boundaries.')
fig=ROOT/'artifacts/slides/slide-08.png'
if fig.exists():D.add_picture(str(fig),width=Inches(6.9))
p('Figure 1. Implemented system architecture. The corresponding diagram in the PowerPoint contains editable native shapes and connectors.','Caption')
tbl(['Module','Main output'],[['Data ingestion','Validated, normalized and duplicate-aware records'],['Issue identification','Product/aspect groups with supporting evidence'],['Priority scoring','Score, priority tier and additive contributions'],['Evidence and workflow','Evidence view, local actions and brand reports'],['Evaluation','Metrics, baselines and reproducible experiment artifacts']],[2.1,4.8])

# 6
page('4. Data ingestion and issue extraction')
h2('4.1 Ingestion')
p('Each input row requires nonempty text. Product, brand, source, date and customer fields provide context when available. The application rejects an import batch containing invalid dates before committing any rows. The standalone engine separately reports invalid dates and excludes them from temporal calculations. Missing information remains visible. Exact IDs and normalized text fingerprints identify duplicate records before issue counts are computed. The fingerprint includes the product ID, which avoids collapsing an identical report across different products.')
p('The distributed real corpus was additionally deduplicated globally by normalized text before import: 119,624 source rows yielded 100,500 retained texts. Benchmark data retain original sentence IDs and spans; generated test fixtures carry explicit provenance. Feedback counts measure feedback prevalence, not units sold or confirmed incidents.')
h2('4.2 Deployed hybrid text models')
p('The engine detects electronics aspect spans using a domain taxonomy, then scores their contexts with a saved TF-IDF logistic-regression model trained on SemEval laptop data. A separate TF-IDF SGD logistic classifier handles general-experience records when no aspect is detected. That model learns overall review sentiment from weak star-rating labels. Aspect detection remains explicit taxonomy logic, rather than a learned extraction model.')
p('Explicit negation, failure, positive-wording and physical-incident guards can override a model prediction. Evidence retains the applied methods, original model prediction, detected terms and source text. The engine groups records by product ID and aspect, retaining brand metadata. Class probabilities are uncalibrated and are not presented as defect probabilities. Model artifacts and hashes are documented in the scoring-policy view.')
h2('4.3 Expected error modes')
p('The taxonomy can miss implicit aspects and unusual wording. Domain shift and clause alignment can misassign sentiment. Safety rules require physical-incident phrases rather than isolated words such as camera flash, but reported incidents still need verification. Neutral review sentiment remains weak under three-star proxy labels. Gold-aspect benchmark scores do not validate the complete extraction pipeline.')

# 7
page('5. Priority formulation and explanation')
p('For each issue, the six factors lie between zero and one. The default policy combines them using normalized nonnegative weights:')
eq('P = 100(0.30S + 0.25F + 0.10T + 0.10N + 0.15E + 0.10R)')
tbl(['Factor','Weight','Operational meaning'],[['S: severity','0.30','Category policy value, increased by explicit impact/safety cues'],['F: frequency','0.25','Negative deduplicated issue records / product feedback'],['T: trend','0.10','Nonnegative growth across adjacent 14-day windows'],['N: negative share','0.10','Negative aspect records / all mentions of that aspect'],['E: completeness','0.15','Presence of expected evidence metadata fields'],['R: customer reach','0.10','Distinct complaining customers / identified product customers']],[1.4,.65,4.85])
p('Explicit, non-negated physical-incident wording sets the issue-priority score to at least 95. This policy override is reported separately from the additive contributions:')
eq('Pfinal = max(P, 95)     when the safety rule triggers')
p('Priority tiers are critical for a safety trigger or score at least 85, high for at least 65, medium for at least 40 and low below 40. These thresholds are documented policy choices. Evidence completeness is a metadata heuristic, not a calibrated confidence score or truth probability.')
p('Trend is max(0, (recent - previous) / max(1, recent + previous)), using adjacent 14-day windows ending at the latest valid record date. Insufficient temporal coverage yields zero trend evidence. The final explanation exposes factor values, weighted contributions and the exact safety adjustment.')

# 8
page('6. Evidence, workflow and operational limits')
h2('6.1 Traceable explanations')
p('A manager can inspect an issue label, product context, priority score, supporting record identifiers and original feedback. The explanation decomposes the deterministic policy score into arithmetic contributions. This establishes how the implemented rule produced the result. It does not establish a causal relationship between a factor and a real business outcome.')
h2('6.2 Brand report')
p('The report export packages the ranked problems and their evidence for discussion with a brand or responsible team. Recommended follow-up actions ask for investigation, diagnostics and a documented response. The export is a local artifact. It does not communicate with a real recipient, prove fault or verify remediation.')
h2('6.3 Human decision record')
p('The workflow records a human owner and action status in local storage. The audit history provides a chronological account of local decisions. Any escalation, supplier restriction or closure requires authorized human judgment and independent verification. A workflow status records what the user entered, not proof that the underlying engineering issue is resolved.')
h2('6.4 Data and privacy')
p('The default application uses public historical review text with documented provenance. Source identifiers are pseudonymized and contact-like text is redacted during preparation. Generated scenarios remain test fixtures. A production enterprise integration would require consent or another appropriate processing basis, data minimization, access control, retention rules and a tested security design. Credentials and real customer identifiers are not needed to run the supplied demonstration.')

# 9 evaluation design
page('7. Experimental design')
p('The evaluation separates whole-review sentiment, gold-aspect sentiment, app-accessibility priority classification, policy scenario behavior and software correctness. They use different references and must not be combined into a single overall accuracy.')
tbl(['Experiment','What it establishes','Boundary'],[['Electronics review sentiment','Agreement with star-derived weak labels on unseen products','Not independent aspect or priority annotations'],['Official aspect benchmark','Polarity prediction given gold aspect terms','Does not measure end-to-end issue or priority accuracy'],['Laptop/restaurant comparison','Task-specific behavior under a context shift','Does not validate enterprise priority transfer'],['Human-labeled accessibility priority','Independent app-review priority and ranking metrics','Does not validate the laptop policy'],['Policy scenarios and sensitivity','Behavior under stated rules and weight changes','Generated labels are not independent ground truth'],['Automated and integration checks','Implementation correctness for tested cases','Not a proof of production reliability']],[1.8,2.5,2.6])
p('The aspect model uses TF-IDF features and logistic regression, with a majority-class baseline and the documented rule baseline. The fixed configuration uses C=2 and balanced class weights, with no hyperparameter search. Conflict annotations are excluded, yielding 638 laptop test aspects from 654 and 1,120 restaurant test aspects from 1,134. One exact sentence overlaps the official laptop train/test split. The overlapping sentence is removed from training before vectorization or fitting, leaving 2,312 nonconflict training aspects. The official test set is unchanged. When gold aspect text is supplied, the task is aspect sentiment given gold spans.')
p('The review model uses a fixed 80/20 product-group split: 78,049 training reviews across 1,958 products and 22,451 test reviews across 490 products. Product and normalized-text overlap are both zero. Stars 1–2 map to negative, 3 to neutral and 4–5 to positive. Only review text enters the model; ratings, product IDs, brands, dates and reviewer IDs are excluded. These weak labels are not independent annotations. No test tuning or held-out refit is performed.')
p('Accessibility Rank supplies independent Low/Medium/High labels for a separate app-review task [11]. Five stratified folds evaluate 301 unique texts. A rating rule, a majority baseline and TF-IDF logistic regression share the evaluation protocol. Fold-specific NDCG@10 uses linear relevance Low=0, Medium=1 and High=2. Laptop-policy scenarios remain consistency checks, and independent validation of that deployed issue policy remains future work. Business benefit requires a real pilot.')

# 10 results loaded
page('8. Measured results and interpretation')
result_path=ROOT/'artifacts/build/report_results.json'
result=json.loads(result_path.read_text()) if result_path.exists() else {}
for para in result.get('paragraphs',[]):p(para)
if result.get('table'):tbl(result['table'][0],result['table'][1:],result.get('widths',[3.2,1.7,2.0]))
for para in result.get('after',[]):p(para)
if not result:p('Results are populated from the reproducible evaluation artifact during the final build.')

#11 implementation
page('9. Implementation status and demonstration')
tbl(['Capability','Current status'],[['CSV ingestion, validation and deduplication','Implemented; real default corpus loaded'],['Aspect detection and priority scoring','Implemented; inspectable taxonomy and policy'],['Evidence-linked dashboard and brand report','Implemented and demonstrated locally'],['Human action record and persistence','Implemented in the local workflow'],['Two trained text sentiment models','Deployed with documented benchmark boundaries'],['Independent accessibility-priority experiment','Measured with five-fold evaluation'],['Independent laptop-policy validation','Remaining'],['Learned multimodal inference and fusion','Remaining'],['Real enterprise deployment and outcomes','Remaining']],[4.3,2.6])
shot=ROOT/'artifacts/screenshots/dashboard-v2.png'
if shot.exists():
    pic=D.add_picture(str(shot),width=Inches(6.9),height=Inches(3.88))
    p('Figure 2. Local analyst workspace processing the real historical review corpus.','Caption')
else:
    p('The supplied source includes the local dashboard. The reproducible demo starts from the root README and exposes the ranked issue queue, factor contributions, evidence records, filters, report export and action history.')

# 12
page('10. Remaining work and research plan')
h2('10.1 Independent priority reference')
p('For laptop issue-level priorities, recruit suitable domain reviewers and define a common annotation rubric before labeling issue groups. Keep disagreement and uncertainty visible, measure inter-rater agreement and document adjudication. Separate model development data from a held-out priority evaluation set. Compare the policy with frequency-only and sentiment-only ranking using the same issue groups and independent labels.')
h2('10.2 Model and robustness experiments')
p('Evaluate a learned aspect extractor against the current taxonomy and strengthen the deployed sentiment models. Report extraction precision/recall/F1, polarity macro-F1 and priority ranking separately. Assess duplicate noise, missing metadata, class imbalance, adversarial wording and sensitivity to weights. Repeat context comparisons without assuming that a laptop policy transfers unchanged.')
h2('10.3 Enterprise validation')
p('Obtain a legitimate enterprise feedback export with documented provenance and a privacy plan. Validate product identifiers, sales denominators and action outcomes. Conduct a manager study to test whether explanations help decisions and whether suggested priorities match investigated incidents. Any claim of time saved or quality improvement requires observed evidence.')
h2('10.4 Multimodal extension')
p('The supplied concept diagram describes image, audio and video processing with fusion. Those modules are future work. Start with a defined task, reusable permitted data and unimodal baselines. Evaluate whether each added modality improves the task, and distinguish an uploaded attachment from an analyzed or verified observation.')
h2('10.5 Approval and paper status')
p('The Review II approval slide awaits a genuine guide approval message. No approval, submission or publication evidence is asserted. The manuscript can be developed after independent priority validation, with current results clearly labeled as application and benchmark findings.')

#13
page('11. Reproducibility and review demonstration')
h2('11.1 Package contents')
p('The project root contains runnable source, data provenance, benchmark data and experiment artifacts. The deliverables directory contains the editable presentation, this implementation report and a presenter guide. The presenter guide includes a Tamil-English explanation, a demonstration sequence and viva questions.')
tbl(['Location','Purpose'],[['README.md','Environment setup, launch and verification commands'],['engine/pipeline.py','Interpretable issue extraction and priority policy'],['data/public/','Published benchmark splits and provenance'],['artifacts/','Measured experiment results and demonstration analysis'],['research/research_findings.md','Verified source review and dataset selection'],['deliverables/','Presentation, report and review preparation material']],[2.5,4.4])
h2('11.2 Demonstration sequence')
p('Launch the local service using the root README. Identify the dataset provenance, inspect the top issue, explain its factor breakdown and show the supporting records. Compare a lower-severity issue, apply a filter, demonstrate CSV validation if time permits, record a local action and export the brand report. Conclude by opening the measured result artifact and explaining what it does and does not establish.')
h2('11.3 Reproduction record')
p('Retain the exact benchmark split, model settings, random seed, metrics JSON and software versions. Do not tune against the official test results. Record dataset source URLs and hashes. Re-run the supplied checks after code or policy changes because reported scores and rankings may otherwise become stale.')

#14
page('References')
refs=[
'[1] M. Pontiki et al. “SemEval-2014 Task 4: Aspect Based Sentiment Analysis.” SemEval, 2014, pp. 27-35. https://aclanthology.org/S14-2004/',
'[2] C. Werner et al. “How angry are your customers? Sentiment analysis of support tickets that escalate.” AffectRE, 2018. Author preprint: https://arxiv.org/abs/2010.13684',
'[3] Mamta et al. “Aspect-Based Multimodal Mining: Unveiling Sentiments, Complaints, and Beyond in User-Generated Content.” ACM Multimedia, 2024. https://doi.org/10.1145/3664647.3681703',
'[4] C. Guo et al. “On Calibration of Modern Neural Networks.” ICML, 2017. https://proceedings.mlr.press/v70/guo17a.html',
'[5] SemEval-2014 Task 4 organizers. “Data and Tools.” https://alt.qcri.org/semeval2014/task4/index.php?id=data-and-tools',
'[6] J. Ni, J. Li and J. McAuley. “Justifying Recommendations using Distantly-Labeled Reviews and Fine-Grained Aspects.” EMNLP-IJCNLP, 2019. https://aclanthology.org/D19-1018/ ; dataset: https://mcauleylab.ucsd.edu/public_datasets/data/amazon_v2/index.html',
'[7] Hugging Face. “SetFit for Aspect Based Sentiment Analysis.” https://huggingface.co/docs/setfit/how_to/absa',
'[8] M. Grootendorst. “BERTopic: Neural topic modeling with a class-based TF-IDF procedure.” 2022. https://arxiv.org/abs/2203.05794',
'[9] VIT SCOPE. CSI4901 Capstone Project Manual, Version 3, AY 2026-27. User-supplied document. Review II structure and assessment instructions.',
'[10] Harsha A. CSI4901 Review I presentation and project report, September 2026. User-supplied documents. Title, guide details, research questions and proposed scope.',
'[11] X. Chai, J. Tizard and K. Blincoe. “Accessibility rank: a machine learning approach for prioritizing accessibility user feedback.” Empirical Software Engineering, 2025. https://doi.org/10.1007/s10664-025-10677-3 ; original CC BY 4.0 dataset: https://zenodo.org/records/14890324'
]
for t in refs:p(t)
p('Web sources checked on 23 October 2026. Dataset mirrors and file-level hashes appear in the local provenance files.')
OUT.parent.mkdir(exist_ok=True)
D.save(OUT)
print(OUT)
