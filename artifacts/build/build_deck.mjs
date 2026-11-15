import fs from 'node:fs/promises';
import path from 'node:path';
import {Presentation, PresentationFile} from '@oai/artifact-tool';

const root = '/Users/harik/Documents/ChatGPT/Harsha major project';
const out = path.join(root,'artifacts/slides');
await fs.mkdir(out,{recursive:true});
const p = Presentation.create({slideSize:{width:1280,height:720}});
const C={navy:'#17243B',teal:'#315BE8',dark:'#1F2B42',muted:'#526078',light:'#F1F4FA',white:'#FFFFFF',line:'#D7DEEA',orange:'#B95D16'};
function box(sl,x,y,w,h,fill='none',line='none',name=''){return sl.shapes.add({geometry:'rect',name,position:{left:x,top:y,width:w,height:h},fill,line:{fill:line,width:line==='none'?0:1}});}
function txt(sl,str,x,y,w,h,size=24,color=C.dark,bold=false,name=''){let q=box(sl,x,y,w,h,'none','none',name);q.text=str;q.text.style={fontSize:size,typeface:'Arial',color,bold,autoFit:'none',wrap:'square',insets:0,verticalAlignment:'top'};return q;}
function slide(title,notes=''){let s=p.slides.add();s.background.fill=C.white;txt(s,title,64,50,1152,80,42,C.navy,true);txt(s,String(p.slides.items.length).padStart(2,'0'),1184,673,40,20,15,C.muted);s.speakerNotes.text=notes;return s;}
function paragraph(s,text,y=164,h=100){return txt(s,text,64,y,1152,h,26);}
function rows(s,items,{y=170,gap=112,size=25}={}){items.forEach((v,i)=>{txt(s,String(i+1).padStart(2,'0'),64,y+i*gap,60,44,29,C.teal,true);txt(s,v,145,y+i*gap,1040,gap-14,size);});}
function cols(s,items,y=180){let gap=44,w=(1152-gap*(items.length-1))/items.length;items.forEach((v,i)=>{let x=64+i*(w+gap);txt(s,v[0],x,y,w,52,28,C.teal,true);txt(s,v[1],x,y+68,w,360,24);});}
function table(s,values,widths,y=172,h=390,size=22){let t=s.tables.add({rows:values.length,columns:values[0].length,left:64,top:y,width:1152,height:h,columnWidths:widths,values});t.borders.assign({fill:C.line,width:1});for(let r=0;r<values.length;r++){t.rows[r].height=h/values.length;for(let c=0;c<values[0].length;c++){let a=t.getCell(r,c);a.fill=r===0?C.navy:(r%2?C.white:C.light);a.text.style={fontSize:size,typeface:'Arial',color:r===0?C.white:C.dark,bold:r===0,insets:12,verticalAlignment:'middle'};}}return t;}
function footer(s,text,y=618){txt(s,text,64,y,1125,40,18,C.muted);}
function node(s,title,sub,x,y,w,h){let a=box(s,x,y,w,h,C.light,C.line);txt(s,title,x+18,y+20,w-36,48,24,C.navy,true);txt(s,sub,x+18,y+78,w-36,h-85,19);return a;}
function arrow(s,a,b,from='right',to='left'){s.shapes.connect(a,b,{kind:'straight',fromSide:from,toSide:to,line:{fill:C.teal,width:3},tail:{type:'triangle',width:'med',length:'med'}});}

// 01 cover
{
let s=p.slides.add();s.background.fill=C.navy;txt(s,'CSI4901 CAPSTONE PROJECT  /  REVIEW II',64,83,1152,28,21,'#B7C7FF',true);
txt(s,'Explainable Enterprise Decision\nIntelligence Framework for\nBusiness Issue Prioritization from\nUnstructured Enterprise Data',64,158,1152,302,51,C.white,true);
txt(s,'Harsha A   22MID0111',64,500,900,40,28,C.white,true);txt(s,'Integrated M.Tech. in CSE (Data Science)\nSchool of Computer Science and Engineering',64,552,750,80,22,'#D9E7ED');txt(s,'Under the guidance of\nDr. Srihari Mandava',870,550,340,76,23,C.white,true);
s.speakerNotes.text='Introduce the project with the laptop complaint example. The submitted title and guide details are retained from Review I. The current local research application processes 100,500 globally distinct historical Amazon Electronics reviews using trained sentiment models and a transparent priority policy. The supplied concept image describes longer-term multimodal directions, which are not claimed as implemented.';
}
// 02 outline
{
let s=slide('Outline','The order follows the CSI4901 Review II presentation requirements. Explain context briefly, then focus on algorithms, the implemented application and measured results.');rows(s,['Introduction, problem and research objectives','Proposed system, architecture and modules','Implementation, experiments and interpretation','Remaining work, approval status and references'],{gap:110});
}
// 03 introduction
{
let s=slide('Enterprise feedback and the priority decision','Use the user’s example: a marketplace sells laptops from several brands. Repeated battery complaints should be investigated alongside other issues. Managers may lack product-domain expertise, so a ranked and traceable queue helps them decide where to investigate first. A complaint is evidence of a reported experience, not proof of a confirmed defect.');
paragraph(s,'An enterprise receives reviews and support tickets for products sold by several brands.',162,82);
cols(s,[['Customer feedback','“Battery stops charging.”\n\n“Delivery arrived late.”\n\n“Packaging has a small dent.”'],['Manager’s decision','Which issue deserves attention first?\n\nWhat evidence supports that order?\n\nWho should investigate it?'],['Brand follow-up','Receive an issue report with supporting records.\n\nAssign a human owner and record the action taken.']],285);
}
// 04 gaps
{
let s=slide('Research gaps carried forward from Review I','These are research gaps framed as questions, not assertions that existing products or studies lack prioritization. Research already addresses feature requests and ticket escalation. The contribution under investigation is a reproducible priority rationale, a consistent evaluation protocol and evidence about transfer across contexts. Sources are listed on the final reference slides.');
table(s,[['Research gap','Question addressed in this project'],['Priority formulation','How can a business priority score be traced to explicit criteria?'],['Evaluation consistency','How do ranking quality, extraction quality and stability behave together?'],['Transfer evidence','How much does performance change across feedback contexts?']],[360,792],175,370,24);
footer(s,'The implemented application and experiments establish a reproducible baseline for these questions.');
}
// 05 problem
{
let s=slide('Problem statement','Explain the difference between identifying negative feedback and deciding what to investigate. A large number of mild complaints can compete with fewer severe reports. We must avoid describing this as a wholly new problem or claiming a universal priority model.');
paragraph(s,'Enterprise feedback contains recurring problems, but raw volume and sentiment alone do not define the business order of action.',165,110);
rows(s,['Group related reports into product and brand issues.','Rank issues using explicit, inspectable criteria.','Show the evidence and retain a human decision trail.'],{y:315,gap:90,size:26});
}
// 06 objectives
{
let s=slide('Research objectives','Objective 1 is the implemented hybrid text-analysis pipeline. Objective 2 is the transparent policy score. Objective 3 covers classification, ranking, sensitivity and evidence tracing. Objective 4 requires further independent and enterprise-context validation. Application functionality alone does not prove generalization.');
rows(s,['Extract issue-level representations from unstructured feedback.','Formulate priority with documented criteria and weights.','Evaluate ranking, extraction and robustness against simple baselines.','Investigate transfer using separately identified feedback contexts.'],{gap:108});
}
// 07 proposed intro
{
let s=slide('Proposed system','The application is a local decision-support workbench. The default corpus contains 100,500 globally unique normalized historical electronics review texts across 2,448 products. It accepts enterprise-shaped CSV records and creates a ranked issue queue. Public data, independent benchmarks and generated test fixtures retain their own provenance. No automated delisting or external messages occur.');
paragraph(s,'A local evidence-linked workbench converts feedback records into an actionable issue queue.',164,90);
cols(s,[['Inputs','100,500 real reviews\n\nProduct and brand metadata\n\nCSV feedback imports'],['Analysis','Two trained sentiment models\n\nTransparent score factors\n\nRanking and evidence trace'],['Outputs','Paginated analyst workspace\n\nBrand and evidence exports\n\nPersistent human action log']],290);
}
// 08 architecture
{
let s=slide('Proposed system architecture','Every box and arrow in this diagram is editable in PowerPoint. The local browser calls a Python service, which stores records and workflow events in SQLite. The engine groups text issues and computes transparent factors. The evaluation pipeline uses separate data provenance and exports reproducible metrics. Dashed or future multimodal processing is omitted from the implemented path.');
let a=node(s,'Feedback input','Real review corpus and CSV imports',64,190,250,160),b=node(s,'Ingestion','Validation, normalization and deduplication',382,190,250,160),c=node(s,'Issue analysis','Aspect taxonomy and trained sentiment',700,190,250,160);arrow(s,a,b);arrow(s,b,c);
let d=node(s,'Priority engine','Weighted criteria and evidence trace',700,425,250,160),e=node(s,'Dashboard','Ranked issues, filters and reports',382,425,250,160),f=node(s,'Human workflow','Owner, status and audit events',64,425,250,160);arrow(s,c,d,'bottom','top');arrow(s,d,e,'left','right');arrow(s,e,f,'left','right');
let db=node(s,'SQLite','Feedback\nIssue state\nAudit log',1015,287,201,200);s.shapes.connect(c,db,{kind:'elbow',fromSide:'right',toSide:'top',line:{fill:C.muted,width:2}});s.shapes.connect(e,db,{kind:'elbow',fromSide:'bottom',toSide:'bottom',line:{fill:C.muted,width:2}});
}
// 09 modules
{
let s=slide('List of modules','Modules map to implemented code and reproducible evidence. Two trained text sentiment models are deployed. Aspect detection and the six-factor business priority score remain explicit policies. Multimodal fusion remains future work.');
table(s,[['Module','Responsibility'],['1. Data ingestion','Validate records and preserve source metadata'],['2. Issue identification','Extract and aggregate reported product problems'],['3. Priority scoring','Compute score factors, rank and priority band'],['4. Evidence and workflow','Explain scores, export reports and track decisions'],['5. Evaluation','Compare baselines and measure robustness']],[390,762],163,440,23);
}
// 10 module1
{
let s=slide('Module 1: ingestion and data quality','Describe schema validation and deduplication as implementation mechanisms, not a claim of production data governance. A real enterprise integration will require access control, retention rules and independent privacy review. Records retain provenance so benchmark sentences cannot be confused with real customers.');
rows(s,['Accept a CSV with feedback text and product or brand context.','Normalize dates and fields, then identify duplicate records.','Preserve source identifiers, corpus provenance and product metadata.','Default to real reviews; identify benchmark and test fixtures separately.'],{gap:108});
}
// 11 module2
{
let s=slide('Module 2: trained text analysis','The deployed pipeline uses a taxonomy to detect aspect spans and the saved SemEval-trained TF-IDF logistic-regression model for aspect sentiment. When no aspect is found, a separate electronics whole-review TF-IDF classifier supplies general-experience sentiment. It trains on 78,049 reviews using star-derived weak labels and holds out 490 products. Explicit negation, failure, positive-wording and physical-incident guards are disclosed. Both model class scores are uncalibrated. Aspect detection is not a trained extraction model, and sentiment accuracy is not priority accuracy.');
cols(s,[['Aspect sentiment','Detect aspect spans using the electronics taxonomy.\n\nApply the trained SemEval TF-IDF model.\n\nRetain terms and evidence.'],['Review fallback','If no aspect is detected, classify the whole review.\n\nUse a separate electronics TF-IDF model.\n\nTraining labels come from stars.'],['Policy and trace','Disclose negation, failure, positive-wording and incident guards.\n\nGroup by product and aspect.\n\nShow methods and source IDs.']],174);
footer(s,'Two deployed text models. Priority is a transparent policy; model scores are uncalibrated.');
}
// 12 formula placeholder loaded later
{
let s=slide('Module 3: transparent priority scoring','The score is a documented policy baseline. Weights and thresholds are design choices rather than learned facts. A score contribution is an arithmetic explanation of this rule and does not establish causal impact. The final implementation-specific equation and values are populated from the verified engine output.');
// Replaced by verified formula configuration before final export.
}
// 13 evidence module
{
let s=slide('Module 4: evidence and human action','The manager can inspect original reports and factor contributions before making an operational decision. Reports are exports for review. No email is sent and no brand is automatically removed. The audit workflow records decisions, not a guarantee that an issue is resolved.');
rows(s,['Inspect supporting feedback, source IDs and timestamps.','Explain the rank through each criterion’s score contribution.','Export a brand report for investigation and follow-up.','Record an owner and decision in the local action workflow.'],{gap:108});
}

// Result slides and final sections are loaded from a verified content file.
const contentFile=path.join(root,'artifacts/build/deck_results.json');
let results={};try{results=JSON.parse(await fs.readFile(contentFile,'utf8'));}catch{}
if(results.formula){let s=p.slides.items[11];txt(s,results.formula,64,174,1152,70,31,C.teal,true,'EditableEquation');table(s,results.factorTable,[260,210,682],255,340,21);footer(s,results.formulaNote);s.speakerNotes.text=results.formulaNotes;}
for(const cfg of results.slides??[]){let s=slide(cfg.title,cfg.notes??'');if(cfg.table)table(s,cfg.table,cfg.widths??[390,382,380],cfg.y??174,cfg.height??360,cfg.fontSize??22);if(cfg.paragraph)paragraph(s,cfg.paragraph,cfg.paragraphY??168,cfg.paragraphH??100);if(cfg.rows)rows(s,cfg.rows,{y:cfg.rowsY??180,gap:cfg.gap??110,size:cfg.fontSize??25});if(cfg.cols)cols(s,cfg.cols,cfg.y??190);if(cfg.footer)footer(s,cfg.footer,cfg.footerY??618);if(cfg.image && await fs.access(path.join(root,cfg.image)).then(()=>true).catch(()=>false)){let b=await fs.readFile(path.join(root,cfg.image));s.images.add({blob:b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength),contentType:'image/png',alt:cfg.alt??'Implemented dashboard',fit:'contain',...(cfg.crop?{crop:cfg.crop}:{}),position:cfg.imagePosition??{left:64,top:164,width:1152,height:425}});}if(cfg.chart){let c=s.charts.add('bar',{position:{left:64,top:180,width:740,height:390},categories:cfg.chart.categories,series:cfg.chart.series.map(v=>({...v,values:v.values.map(n=>Number(n.toFixed(6)))})),hasLegend:false,dataLabels:{showValue:true,position:'outEnd',numberFormatCode:'0.000'},xAxis:{textStyle:{typeface:'Arial',fontSize:21}},yAxis:{min:0,max:1,numberFormatCode:'0.0',majorGridlines:{fill:C.line,width:1},textStyle:{typeface:'Arial',fontSize:18}}});let utils=await import('/Users/harik/.codex/plugins/cache/openai-primary-runtime/presentations/26.1017.22136/skills/presentations/container_tools/artifact_tool_utils.mjs');utils.applyPresentationChartFont(c,{fontFamily:'Arial'});txt(s,cfg.chart.explanation,865,190,350,370,24);}}
await (await PresentationFile.exportPptx(p)).save(path.join(root,'artifacts/build/review2-draft.pptx'));
await fs.writeFile(path.join(root,'artifacts/build/speaker_notes.json'),JSON.stringify(p.slides.items.map((s,i)=>({slide:i+1,notes:s.speakerNotes.text})),null,2));
if(process.argv.includes('--render')){for(let i=0;i<p.slides.items.length;i++){let png=await p.export({slide:p.slides.items[i],format:'png',scale:1.4});await fs.writeFile(path.join(out,`slide-${String(i+1).padStart(2,'0')}.png`),new Uint8Array(await png.arrayBuffer()));}await fs.writeFile(path.join(out,'montage.webp'),new Uint8Array(await (await p.export({format:'webp',montage:true})).arrayBuffer()));}
console.log(JSON.stringify({slides:p.slides.items.length,draft:'artifacts/build/review2-draft.pptx'}));
