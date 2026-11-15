'use strict';
const $ = selector => document.querySelector(selector);
const esc = value => String(value ?? '').replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
const num = (value, digits=0) => Number(value || 0).toLocaleString('en-US', {maximumFractionDigits:digits, minimumFractionDigits:digits});
const pct = value => num(Number(value || 0) * 100, 1) + '%';
const pretty = value => String(value || '').replaceAll('_',' ').replace(/\b\w/g, c => c.toUpperCase());
const fmtDate = value => { const date = new Date(value); return value && !Number.isNaN(date.valueOf()) ? date.toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'}) : 'Date unavailable'; };
const sentimentMethods = {tfidf_logistic_regression:'Aspect sentiment model',electronics_review_tfidf:'Review sentiment model',explicit_negation_guard:'Negation rule',explicit_failure_guard:'Failure rule',explicit_positive_guard:'Positive wording rule',safety_rule:'Safety rule'};
const labels = {severity:'Severity',frequency:'Complaint prevalence',trend:'Recent growth',negative_sentiment:'Negative sentiment',evidence_completeness:'Evidence completeness',customer_reach:'Customer reach'};
const iconPaths = {
 grid:'<rect x="3" y="3" width="7" height="7" rx="1.3"/><rect x="14" y="3" width="7" height="7" rx="1.3"/><rect x="3" y="14" width="7" height="7" rx="1.3"/><rect x="14" y="14" width="7" height="7" rx="1.3"/>',
 list:'<path d="M8 5h13M8 12h13M8 19h13"/><path d="M3 5h.01M3 12h.01M3 19h.01"/>',
 file:'<path d="M14 2H5a1 1 0 0 0-1 1v18a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1V8z"/><path d="M14 2v6h6M8 12h8M8 16h8"/>',
 check:'<rect x="3" y="3" width="18" height="18" rx="3"/><path d="m7 12 3 3 7-7"/>',
 database:'<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v7c0 4 16 4 16 0V5M4 12v7c0 4 16 4 16 0v-7"/>',
 chart:'<path d="M4 3v17h17M8 15v-4M13 15V6M18 15V9"/>',
 sliders:'<path d="M4 7h5M15 7h5M4 17h10M19 17h1"/><circle cx="12" cy="7" r="3"/><circle cx="16" cy="17" r="3"/>',
 help:'<circle cx="12" cy="12" r="9"/><path d="M9.3 8.6a2.9 2.9 0 1 1 5 2c-1.3.7-2.3 1.3-2.3 3M12 17h.01"/>',
 download:'<path d="M12 3v12m-4-4 4 4 4-4M4 15v5h16v-5"/>',
 upload:'<path d="M12 16V4m-4 4 4-4 4 4M4 15v5h16v-5"/>',
 plus:'<path d="M12 5v14M5 12h14"/>',
 search:'<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/>',
 'chevron-right':'<path d="m9 5 7 7-7 7"/>',
 'chevron-left':'<path d="m15 5-7 7 7 7"/>',
 info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7h.01"/>',
 shield:'<path d="m12 2 8 3v6c0 5-8 10-8 10S4 16 4 11V5z"/><path d="m8 11 3 3 5-5"/>',
 arrow:'<path d="M5 12h14m-6-6 6 6-6 6"/>',
 refresh:'<path d="M20 7v5h-5M4 17v-5h5M6 6a8 8 0 0 1 14 6M4 12a8 8 0 0 0 14 6"/>'
};
const icon = name => `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">${iconPaths[name] || iconPaths.file}</svg>`;
function hydrateIcons(scope=document) { scope.querySelectorAll('[data-icon]').forEach(el => {el.innerHTML=icon(el.dataset.icon);}); }
const pageCopy = {
 overview:['Customer feedback intelligence','Identify recurring product issues and decide what to investigate next.','Overview'],
 issues:['Issue queue','Search the complete issue backlog, compare priorities and investigate the evidence.','Issue queue'],
 evidence:['Review explorer','Read original feedback, inspect source identifiers and trace reported experiences.','Review explorer'],
 actions:['Action tracker','Assign responsibility, record an investigation and follow the decision history.','Action tracker'],
 sources:['Data sources','Understand where the feedback comes from and what this dataset can support.','Data sources'],
 evaluation:['Model evaluation','Inspect measured classification and ranking results against their baselines.','Model evaluation'],
 method:['Scoring policy','Inspect the active text pipeline and control how issue priorities are calculated.','Scoring policy']
};
const state = {page:'overview',dataset:null,data:null,datasets:[],metrics:null,health:{},cache:new Map(),request:0,viewRequest:0,drawerRequest:0,recordOffset:0,recordQuery:'',issueOffset:0,issueLimit:25,issueQuery:'',tier:'all',sort:'priority',brand:'',status:'all',actionStatus:'open',actionOffset:0};
const query = values => new URLSearchParams(Object.fromEntries(Object.entries(values).filter(([,v])=>v!==undefined && v!==null && v!==''))).toString();
async function api(path, body) {
 const response = await fetch(path, body===undefined ? {cache:'no-store'} : {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
 let data; try {data=await response.json();} catch {throw Error(`The server returned an unreadable response (${response.status}).`);}
 if(!response.ok)throw Error(data.error || `Request failed (${response.status}).`);
 return data;
}
function toast(message) { $('#toast').textContent=message;$('#toast').classList.add('show');clearTimeout(toast.timer);toast.timer=setTimeout(()=>$('#toast').classList.remove('show'),5500); }
function setLoading(value,title='Opening your workspace',detail='Loading analysis results.') { $('#loading').classList.toggle('hidden',!value);$('#loading-title').textContent=title;$('#loading-detail').textContent=detail;$('#job-progress').classList.add('hidden'); }
function empty(title,detail='',retry=false) {return `<div class="empty">${icon('search')}<strong>${esc(title)}</strong><p>${esc(detail)}</p>${retry?'<button class="button secondary" id="retry-page">Try again</button>':''}</div>`;}
const badge = (value, status=false) => `<span class="badge ${status?'status ':''}${esc(value || 'open')}">${esc(pretty(value || 'open'))}</span>`;
function cacheIssues(items) {(items || []).forEach(issue=>state.cache.set(issue.id,issue));return items || [];}
function overview() {return state.data?.overview || {};}
function issueTotal() {return Number(overview().issue_count ?? state.data?.issues_total ?? state.data?.summary?.issue_count ?? 0);}
function publicData(dataset) {return ['public','public_research'].includes(dataset?.kind) || /amazon|semeval|accessibility/i.test(dataset?.id || '');}
function modelInfo() {
 const config=state.data?.pipeline || state.data?.config || {};
 const method=config.sentiment_method || config.sentiment_backend || config.sentiment_model || '';
 const learned=/tfidf|logistic|hybrid|supervised|trained|ml/i.test(config.sentiment_backend || (typeof method==='string'?method:JSON.stringify(method)));
 return {config,method:typeof method==='string'?method:'',learned,title:learned?'Trained sentiment model + issue rules':'Transparent text rules'};
}
function provenanceText(dataset) {
 if(dataset.kind==='synthetic')return '<strong>Fictional scenario.</strong> Records and operational metadata are generated for workflow testing.';
 if(publicData(dataset))return '<strong>Public review corpus.</strong> These are historical customer reviews. Priorities describe reported issues, not verified product defects.';
 return '<strong>Imported feedback.</strong> Local analysis of your uploaded records. Check data quality and extracted evidence before taking action.';
}
function selectPage(page) {
 state.page=page in pageCopy?page:'overview';state.viewRequest++;
 document.querySelectorAll('.nav').forEach(el=>{el.classList.toggle('active',el.dataset.page===state.page);el.setAttribute('aria-current',el.dataset.page===state.page?'page':'false');});
 const [title,subtitle,crumb]=pageCopy[state.page];$('#heading').textContent=title;$('#subheading').textContent=subtitle;$('#page-crumb').textContent=crumb;
 history.replaceState(null,'','#'+state.page);
 if(state.data)render();
}
async function loadDatasets(preferred) {
 state.datasets=await api('/api/datasets');
 const requested=preferred || state.dataset;
 const saved=localStorage.getItem('signaldesk.ui.version')==='2'?localStorage.getItem('signaldesk.dataset'):null;
 const largest=state.datasets.filter(publicData).sort((a,b)=>(b.row_count||0)-(a.row_count||0))[0];
 state.dataset=state.datasets.some(d=>d.id===requested)?requested : state.datasets.find(d=>d.id===saved && d.kind!=='synthetic')?.id || largest?.id || state.datasets.find(d=>d.kind!=='synthetic')?.id || state.datasets[0]?.id;
 $('#dataset-select').innerHTML=state.datasets.map(d=>`<option value="${esc(d.id)}">${esc(d.name)}${d.kind==='synthetic'?' (fictional scenario)':''}</option>`).join('');
 $('#dataset-select').value=state.dataset || '';
}
async function changeDataset(id) {
 state.dataset=id;state.issueOffset=0;state.actionOffset=0;state.recordOffset=0;state.issueQuery='';state.recordQuery='';state.brand='';state.tier='all';state.status='all';state.cache.clear();
 $('#dataset-select').value=id;$('#issue-dialog').close();await loadDashboard();
}
async function waitJob(id,request) {
 const start=Date.now();
 while(Date.now()-start<45*60*1000) {
  if(request!==state.request)return false;
  const job=await api('/api/jobs/'+encodeURIComponent(id));
  if(job.status==='failed')throw Error(job.error || 'Analysis did not complete. Retry this dataset from the workspace.');
  if(job.status==='complete')return true;
  const processed=Number(job.processed || 0),total=Number(job.total || 0);
  setLoading(true,pretty(job.stage || 'Analyzing feedback'),total?`${num(processed)} of ${num(total)} records processed. You can leave this page open.`:'Analysis is running in the background. You can leave this page open.');
  if(total){$('#job-progress').classList.remove('hidden');$('#job-progress>div').style.width=Math.min(100,100*processed/total)+'%';}
  await new Promise(resolve=>setTimeout(resolve,1200));
 }
 throw Error('Analysis is still running. Refresh the workspace to check the saved job status.');
}
async function loadDashboard() {
 const request=++state.request;state.viewRequest++;state.data=null;state.metrics=null;state.cache.clear();$('#view').innerHTML='';setLoading(true,'Loading the active dataset','Retrieving analysis and evidence coverage.');$('#system-state').textContent='Loading';
 $('#export-button').disabled=true;
 try {
  const data=await api('/api/dashboard?'+query({dataset:state.dataset}));
  if(request!==state.request)return;
  $('#dataset-count').textContent=num(data.dataset.row_count)+' records';
  $('#provenance-banner').classList.toggle('synthetic',data.dataset.kind==='synthetic');
  $('#provenance-banner').innerHTML=icon('info')+'<span>'+provenanceText(data.dataset)+'</span>';
  $('#analysis-time').textContent=data.analyzed_at?`Analyzed ${fmtDate(data.analyzed_at)}`:'Analysis in progress';
  if(data.job){const completed=await waitJob(data.job.id || data.job.job_id,request);if(completed)await loadDashboard();return;}
  state.data=data;cacheIssues(data.issues);localStorage.setItem('signaldesk.dataset',state.dataset);$('#nav-count').textContent=Intl.NumberFormat('en-US',{notation:'compact',maximumFractionDigits:1}).format(issueTotal());$('#nav-count').title=num(issueTotal())+' issue groups';$('#system-state').textContent='Ready';$('#export-button').disabled=false;setLoading(false);
  if(data.dataset.error){$('#view').innerHTML=empty('Analysis needs attention',data.dataset.error,true);$('#retry-page').onclick=()=>rerun();return;}
  await render();
 } catch(error) {
  if(request!==state.request)return;
  setLoading(false);$('#system-state').textContent='Needs attention';$('#view').innerHTML=empty('Could not open this dataset',error.message,true);$('#retry-page').onclick=loadDashboard;
 }
}
async function rerun(config) {
 const request=++state.request;$('#view').innerHTML='';setLoading(true,'Recalculating this dataset','The full dataset is processed using the updated policy.');
 try {const job=await api('/api/analyze',{dataset_id:state.dataset,config});if(await waitJob(job.job_id || job.id,request)){await loadDashboard();toast('Analysis updated.');}}
 catch(error){setLoading(false);toast(error.message);await loadDashboard();}
}
async function render() {
 const functions={overview:renderOverview,issues:renderIssues,evidence:renderEvidence,actions:renderActions,sources:renderSources,evaluation:renderEvaluation,method:renderMethod};
 const page=state.page,dataset=state.dataset;
 try {await functions[page]();if(page===state.page&&dataset===state.dataset)bindContent();} catch(error){if(page!==state.page||dataset!==state.dataset)return;$('#view').innerHTML=empty('This view could not load',error.message,true);$('#retry-page').onclick=render;}
}
function bindContent(scope=document) {
 scope.querySelectorAll('[data-issue]').forEach(el=>{el.onclick=()=>openIssue(el.dataset.issue);if(el.tagName==='TR'){el.tabIndex=0;el.setAttribute('role','button');el.onkeydown=event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();openIssue(el.dataset.issue);}};}});
 scope.querySelectorAll('[data-go]').forEach(el=>el.onclick=()=>selectPage(el.dataset.go));
 scope.querySelectorAll('[data-dataset]').forEach(el=>el.onclick=()=>changeDataset(el.dataset.dataset));
 hydrateIcons(scope);
}
function issueTable(items,compact=false,actions=false) {
 if(!items.length)return empty('No issues match these filters','Try a different search or clear the priority, brand and status filters.');
 return `<div class="table-wrap"><table><thead><tr><th>Rank</th><th>Issue / product</th><th>Priority</th><th>Score</th><th>Complaints</th>${compact?'':actions?'<th>Owner</th><th>Due date</th><th>Status</th>':'<th>Frequency rank</th><th>Status</th>'}</tr></thead><tbody>${items.map(item=>`<tr class="issue-row" data-issue="${esc(item.id)}" aria-label="Inspect ${esc(item.title)} for ${esc(item.product_name)}"><td class="rank">${num(item.rank)}</td><td><span class="issue-name">${esc(item.title)}</span><span class="issue-meta" title="${esc(item.product_name)}">${esc(item.product_name || item.product_id)}${item.brand && item.brand!=='Unknown'?' / '+esc(item.brand):''}</span></td><td>${badge(item.tier)}</td><td class="score">${num(item.priority_score,1)}</td><td class="count">${num(item.complaint_count)}</td>${compact?'':actions?`<td>${esc(item.workflow?.owner || 'Unassigned')}</td><td class="due ${isOverdue(item.workflow)?'overdue':''}">${item.workflow?.due_date?fmtDate(item.workflow.due_date):'—'}</td><td>${badge(item.workflow?.status,true)}</td>`:`<td class="count">${item.baseline_ranks?.frequency?'#'+num(item.baseline_ranks.frequency):'—'}</td><td>${badge(item.workflow?.status,true)}</td>`}</tr>`).join('')}</tbody></table></div>`;
}
function isOverdue(workflow) {return workflow?.due_date && !['resolved','dismissed'].includes(workflow.status) && workflow.due_date < new Date().toISOString().slice(0,10);}
function stat(label,value,note,critical=false) {return `<article class="stat"><div class="stat-label">${esc(label)}</div><div class="stat-value${critical?' critical':''}">${value}</div><div class="stat-note">${esc(note)}</div></article>`;}
function factorBars(issue,max=30) {return Object.entries(issue.factors || {}).sort((a,b)=>b[1].contribution-a[1].contribution).map(([key,factor])=>`<div class="factor"><div class="factor-label"><span>${esc(labels[key] || pretty(key))}</span><strong>${num(factor.contribution,1)} pts</strong></div><div class="bar-track"><div class="bar-fill" style="width:${Math.max(0,Math.min(100,100*Number(factor.contribution || 0)/max))}%"></div></div></div>`).join('');}
function renderOverview() {
 const data=state.data,summary=data.summary || {},info=overview(),items=data.issues || [],top=items[0],sourceCounts=summary.source_counts || {};
 const unique=summary.unique_records ?? data.dataset.row_count;
 const active=Object.entries(info.workflow_counts || {}).filter(([status])=>!['resolved','dismissed'].includes(status)).reduce((total,[,value])=>total+value,0);
 $('#view').innerHTML=`<div class="stats-strip">${stat('Feedback analyzed',num(unique),`${num(summary.duplicates_removed)} exact duplicates excluded`)}${stat('Issue groups',num(issueTotal()),`${num(active)} open or under investigation`)}${stat('Critical review',num(info.tier_counts?.critical ?? summary.critical_issues),'Includes reported safety cues',true)}${stat('Products represented',num(info.product_count ?? summary.product_count),'Distinct product identifiers')}</div>
 <div class="overview-grid"><div class="stack"><section class="panel"><div class="panel-head"><div><h2>Highest-priority issues</h2><p>Investigate the evidence before assigning an action</p></div><button class="text-button" data-go="issues">Open queue ${icon('chevron-right')}</button></div>${items.length?issueTable(items.slice(0,7),true):empty('No complaint issues identified','Explore the original reviews or import product feedback. The current issue taxonomy may not cover this dataset.')}<div class="panel-foot"><span>Showing ${Math.min(items.length,7)} of ${num(issueTotal())} issue groups</span><span>Score range 0–100</span></div></section>
 <section class="panel"><div class="panel-head"><div><h2>Where issues accumulate</h2><p>Complaint records grouped by product aspect</p></div></div><div class="panel-body">${aspectBars(info.top_aspects || [])}</div></section>
 <section class="panel"><div class="panel-head"><div><h2>Review timeline</h2><p>Historical review volume in this corpus</p></div></div><div class="panel-body">${timeline(info.monthly_reviews || [])}<p class="chart-note">Dates come from source records. Review volume is not a product failure rate or a count of units sold.</p></div></section></div>
 <div class="right-column stack">${top?`<section class="panel focus-panel"><div class="panel-head"><div><span>First in the review queue</span><h2>${esc(top.title)}</h2><p class="focus-product">${esc(top.product_name)}</p></div>${badge(top.tier)}</div><div class="focus-score"><strong>${num(top.priority_score,1)}</strong><span>/100 priority score</span></div><div class="panel-body"><p>${top.safety_override?'Safety language triggered the disclosed issue-priority floor. Verify the reported experience before escalating.':`${num(top.complaint_count)} complaint records support this issue. Each factor contributes to the score below.`}</p>${factorBars(top)}${top.safety_override?`<div class="adjustment"><span>Safety adjustment</span><strong>+${num(top.safety_adjustment,1)} pts</strong></div>`:''}<button class="button primary full-width" data-issue="${esc(top.id)}">Investigate issue ${icon('arrow')}</button></div></section>`:''}
 <section class="panel"><div class="panel-head"><h2>Analysis coverage</h2></div><div class="panel-body"><div class="coverage-row"><span>Evidence completeness</span><strong>${pct(info.mean_evidence_completeness)}</strong></div><div class="coverage-row"><span>Active text pipeline</span><strong>${modelInfo().learned?'Trained model':'Text rules'}</strong></div>${Object.entries(sourceCounts).slice(0,5).map(([source,count])=>`<div class="coverage-row"><span>${esc(pretty(source))}</span><strong>${num(count)}</strong></div>`).join('')}<p class="chart-note">Completeness measures metadata availability. It is not a probability that a complaint is true.</p><button class="text-button" data-go="sources">Inspect data provenance ${icon('chevron-right')}</button></div></section></div></div>`;
}
function aspectBars(rows) {
 if(!rows.length)return '<p class="secondary-text">Aspect aggregates are not yet available for this dataset.</p>';
 const data=rows.slice(0,7),max=Math.max(1,...data.map(row=>Number(row.count || 0)));
 return `<div class="horizontal-bars">${data.map(row=>`<div><div class="horizontal-bar-label"><span>${esc(pretty(row.name))}</span><strong>${num(row.count)}</strong></div><div class="bar-track"><div class="bar-fill" style="width:${100*row.count/max}%"></div></div></div>`).join('')}</div>`;
}
function timeline(rows) {
 const data=rows.filter(row=>row.month).slice(-12);
 if(!data.length)return '<p class="secondary-text">No usable source dates are available. Temporal trends are not inferred.</p>';
 const max=Math.max(1,...data.map(row=>Number(row.count || 0))),width=720,height=190,left=44,plot=650,step=plot/data.length;
 return `<svg class="trend-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="Historical review counts by month"><path d="M${left} 145H${width-12}" stroke="#dce4ef" fill="none"/><text x="0" y="20" class="chart-axis">${num(max)}</text><text x="24" y="146" class="chart-axis">0</text>${data.map((row,index)=>{const h=Number(row.count)/max*117,x=left+index*step+step*.15;return `<rect x="${x}" y="${145-h}" width="${step*.7}" height="${Math.max(1,h)}" rx="3" fill="${index===data.length-1?'#315be8':'#b6c7ef'}"><title>${esc(row.month)}: ${num(row.count)} reviews</title></rect><text x="${x+step*.35}" y="168" text-anchor="middle" class="chart-axis">${esc(row.month.slice(2))}</text>`;}).join('')}</svg>`;
}
function pagination(total,offset,limit,kind='issues') {return `<div class="pagination"><span>${total?`${num(offset+1)}–${num(Math.min(offset+limit,total))} of ${num(total)} ${kind}`:`No ${kind}`}</span><div><button class="button secondary" data-prev ${offset===0?'disabled':''}>${icon('chevron-left')}Previous</button><button class="button secondary" data-next ${offset+limit>=total?'disabled':''}>Next${icon('chevron-right')}</button></div></div>`;}
function filtersMarkup() {
 const brands=overview().brands || [];
 return `<div class="toolbar"><div class="search-wrap">${icon('search')}<input type="search" class="search" id="issue-search" placeholder="Search issue, product or brand" aria-label="Search all issues" value="${esc(state.issueQuery)}"></div><select id="tier-filter" class="filter-select" aria-label="Priority level"><option value="all">All priorities</option>${['critical','high','medium','low'].map(tier=>`<option value="${tier}" ${state.tier===tier?'selected':''}>${pretty(tier)}</option>`).join('')}</select><select id="brand-filter" class="filter-select" aria-label="Brand"><option value="">All brands</option>${brands.map(brand=>`<option value="${esc(brand)}" ${state.brand===brand?'selected':''}>${esc(brand)}</option>`).join('')}</select><select id="status-filter" class="filter-select" aria-label="Action status"><option value="all">All statuses</option>${['open','reviewing','assigned','resolved','dismissed'].map(status=>`<option value="${status}" ${state.status===status?'selected':''}>${pretty(status)}</option>`).join('')}</select></div><div class="filter-row-secondary"><div><label for="sort-filter">Order by</label><select id="sort-filter" aria-label="Issue ordering"><option value="priority">Priority score</option><option value="frequency">Complaint frequency</option><option value="negative">Negative sentiment</option></select><span id="issue-total"></span></div><div><label for="page-size">Rows per page</label><select id="page-size"><option value="25">25</option><option value="50">50</option><option value="100">100</option></select><button class="text-button" id="clear-filters">Clear filters</button></div></div>`;
}
async function renderIssues() {
 const token=++state.viewRequest,dataset=state.dataset;
 $('#view').innerHTML=filtersMarkup()+'<section class="panel" id="issues-results"></section><p class="page-note">Alternative ordering supports comparison with the priority policy. The rank column always shows the policy rank. A high score is a reason to review evidence, not a confirmed defect.</p>';
 $('#sort-filter').value=state.sort;$('#page-size').value=state.issueLimit;
 let timer,request=0;
 async function load() {
  const call=++request,offset=state.issueOffset;
  $('#issues-results').innerHTML='<div class="loading-table"><div class="spinner"></div>Loading matching issues</div>';
  try {
   const result=await api('/api/issues?'+query({dataset,offset,limit:state.issueLimit,q:state.issueQuery,tier:state.tier==='all'?'':state.tier,brand:state.brand,status:state.status==='all'?'':state.status,sort:state.sort}));
   if(token!==state.viewRequest||call!==request||dataset!==state.dataset)return;
   cacheIssues(result.items);$('#issue-total').textContent=num(result.total)+' matching issues';
   $('#issues-results').innerHTML=issueTable(result.items)+pagination(result.total,result.offset,state.issueLimit);
   $('#issues-results [data-prev]').onclick=()=>{state.issueOffset=Math.max(0,state.issueOffset-state.issueLimit);load();};$('#issues-results [data-next]').onclick=()=>{state.issueOffset+=state.issueLimit;load();};bindContent($('#issues-results'));
  } catch(error){if(token===state.viewRequest){$('#issues-results').innerHTML=empty('Could not load the issue queue',error.message,true);$('#retry-page').onclick=load;}}
 }
 $('#issue-search').oninput=event=>{state.issueQuery=event.target.value;state.issueOffset=0;clearTimeout(timer);timer=setTimeout(load,300);};
 for(const [id,key] of [['tier-filter','tier'],['brand-filter','brand'],['status-filter','status'],['sort-filter','sort'],['page-size','issueLimit']])$('#'+id).onchange=event=>{state[key]=key==='issueLimit'?Number(event.target.value):event.target.value;state.issueOffset=0;load();};
 $('#clear-filters').onclick=()=>{state.issueOffset=0;state.issueQuery='';state.tier='all';state.brand='';state.status='all';state.sort='priority';renderIssues();};await load();
}
function evidenceCard(record,snippet=false) {
 const source=pretty(record.source || 'Review'),text=snippet?(record.full_text || record.text):record.text,id=record.record_id || record.id || 'Source record';
 const sentiment=record.sentiment,method=record.sentiment_methods?.map(method=>sentimentMethods[method] || pretty(method)).join(' / ') || record.sentiment_source || record.sentiment_method || (modelInfo().learned?'Active sentiment pipeline':'Lexical rules');
 const confidence=undefined;
 return `<article class="evidence-card"><div class="meta"><span class="record-id" title="${esc(id)}">${esc(id)}</span><span>${esc(source)}</span>${record.rating?`<span class="rating">${num(record.rating,1)} / 5</span>`:''}</div><blockquote>“${esc(String(text || '').length>850?String(text).slice(0,850)+'…':text)}”</blockquote>${String(text || '').length>850?`<details class="full-review"><summary>Read full review</summary><p>${esc(text)}</p></details>`:''}<div class="bottom"><span class="evidence-product" title="${esc(record.product_name || record.product_id)}">${esc(record.product_name || record.product_id || 'Product not supplied')}</span><span>${fmtDate(record.created_at)}</span></div>${snippet&&sentiment?`<div class="sentiment-line"><strong class="sentiment-${esc(sentiment)}">${esc(pretty(sentiment))}</strong><span>${esc(pretty(method))}</span>${confidence!==undefined?`<span>Model score ${pct(confidence)}</span>`:''}${record.model_prediction && record.model_prediction!==sentiment?`<span>Before rule: ${esc(pretty(record.model_prediction))}</span>`:''}${record.safety?'<span>Safety language detected</span>':''}</div>`:''}</article>`;
}
async function renderEvidence() {
 const token=++state.viewRequest,dataset=state.dataset;
 $('#view').innerHTML=`<div class="toolbar"><div class="search-wrap">${icon('search')}<input id="record-search" class="search" type="search" placeholder="Search original customer feedback" aria-label="Search original reviews" value="${esc(state.recordQuery)}"></div><span class="secondary-text">Original source identifiers are retained</span></div><div id="evidence-results"></div>`;
 let timer,request=0;
 async function load() {
  const call=++request,offset=state.recordOffset;
  $('#evidence-results').innerHTML='<div class="loading-table"><div class="spinner"></div>Retrieving source records</div>';
  try {
   const result=await api('/api/records?'+query({dataset,offset,limit:12,q:state.recordQuery}));
   if(token!==state.viewRequest||call!==request||dataset!==state.dataset)return;
   $('#evidence-results').innerHTML=result.total?`<div class="evidence-grid">${result.records.map(record=>evidenceCard(record)).join('')}</div>${pagination(result.total,offset,12,'records')}`:empty('No reviews match this search','Try a product name, a specific problem or a shorter phrase.');
   if(result.total){$('#evidence-results [data-prev]').onclick=()=>{state.recordOffset=Math.max(0,state.recordOffset-12);load();};$('#evidence-results [data-next]').onclick=()=>{state.recordOffset+=12;load();};}
  } catch(error){if(token===state.viewRequest)$('#evidence-results').innerHTML=empty('Could not retrieve reviews',error.message);}
 }
 $('#record-search').oninput=event=>{state.recordQuery=event.target.value;state.recordOffset=0;clearTimeout(timer);timer=setTimeout(load,300);};await load();
}
async function renderActions() {
 const token=++state.viewRequest,dataset=state.dataset,counts=overview().workflow_counts || {};
 $('#view').innerHTML=`<div class="tabs" role="group" aria-label="Filter actions by status">${['open','reviewing','assigned','resolved','dismissed'].map(status=>`<button class="tab ${state.actionStatus===status?'active':''}" data-action-status="${status}">${pretty(status)}<strong>${num(counts[status])}</strong></button>`).join('')}</div><section class="panel" id="action-results"></section><p class="page-note">Open an issue to assign an owner, set a due date and record a decision. Statuses reflect the actions entered here; they do not verify that a product defect has been resolved.</p><section class="panel audit"><div class="panel-head"><div><h2>Decision history</h2><p>Saved changes in this dataset</p></div></div><div class="panel-body" id="audit-list"><p class="secondary-text">Loading the audit trail…</p></div></section>`;
 document.querySelectorAll('[data-action-status]').forEach(button=>button.onclick=()=>{state.actionStatus=button.dataset.actionStatus;state.actionOffset=0;renderActions();});
 async function loadActions() {
  $('#action-results').innerHTML='<div class="loading-table"><div class="spinner"></div>Loading actions</div>';
  try {
   const result=await api('/api/issues?'+query({dataset,offset:state.actionOffset,limit:25,status:state.actionStatus,sort:'priority'}));
   if(token!==state.viewRequest||dataset!==state.dataset)return;
   cacheIssues(result.items);$('#action-results').innerHTML=issueTable(result.items,false,true)+pagination(result.total,state.actionOffset,25,'issues');
   $('#action-results [data-prev]').onclick=()=>{state.actionOffset=Math.max(0,state.actionOffset-25);loadActions();};$('#action-results [data-next]').onclick=()=>{state.actionOffset+=25;loadActions();};bindContent($('#action-results'));
  }catch(error){if(token===state.viewRequest)$('#action-results').innerHTML=empty('Could not load actions',error.message);}
 }
 async function loadAudit() {
  try {
   const rows=await api('/api/audit?'+query({dataset}));
   if(token!==state.viewRequest||dataset!==state.dataset)return;
   $('#audit-list').innerHTML=rows.length?rows.map(row=>{
    let payload={};try{payload=typeof row.payload==='string'?JSON.parse(row.payload):row.payload || {};}catch{}
    const item=state.cache.get(row.issue_id),name=item?`${item.title} / ${item.product_name}`:row.issue_id || 'Dataset';
    return `<div class="audit-line"><div><strong>${row.action==='dataset_import'?`Imported ${num(payload.rows)} records`:`${esc(pretty(payload.status || row.action))}${payload.owner?' — '+esc(payload.owner):''}`}</strong><p>${esc(name)}</p>${payload.note?`<p>${esc(payload.note)}</p>`:''}</div><time>${esc(new Date(row.created_at).toLocaleString('en-GB',{dateStyle:'medium',timeStyle:'short'}))}</time></div>`;
   }).join(''):'<p class="secondary-text">No decisions have been recorded yet. Open an issue to begin an investigation.</p>';
  }catch(error){if(token===state.viewRequest)$('#audit-list').innerHTML=`<p class="form-error">${esc(error.message)}</p>`;}
 }
 await Promise.all([loadActions(),loadAudit()]);
}
function safeUrl(value) {try {const url=new URL(value);return ['http:','https:'].includes(url.protocol)?url.href:null;}catch{return null;}}
function flattenMetadata(value,prefix='',depth=0) {
 if(!value || typeof value!=='object' || depth>2)return [];
 return Object.entries(value).flatMap(([key,item])=>{
  const name=prefix?prefix+' / '+pretty(key):pretty(key);
  if(item===null || item===undefined)return [];
  if(typeof item==='object'&&!Array.isArray(item))return flattenMetadata(item,name,depth+1);
  return [[name,Array.isArray(item)?item.map(x=>typeof x==='object'?JSON.stringify(x):String(x)).join('; '):String(item)]];
 });
}
function renderSources() {
 const dataset=state.data.dataset,summary=state.data.summary || {},info=overview(),meta=dataset.metadata || {},kind=dataset.kind==='synthetic'?'Fictional workflow scenario':publicData(dataset)?'Public review dataset':'Locally imported feedback';
 const rows=flattenMetadata(meta),links=rows.filter(([,value])=>safeUrl(value)),notes=rows.filter(([key,value])=>/source|provenance|sampl|licen|caveat|limit|date|record|product|period|title|domain|dedup/i.test(key)&&!safeUrl(value));
 $('#view').innerHTML=`<div class="source-summary"><section class="panel"><div class="panel-head"><div><h2>${esc(dataset.name)}</h2><p>${esc(kind)}</p></div>${icon('database')}</div><div class="panel-body"><dl class="definition-list"><div><dt>Source records</dt><dd>${num(dataset.row_count)}</dd></div><div><dt>Unique feedback</dt><dd>${num(summary.unique_records ?? dataset.row_count)}</dd></div><div><dt>Products</dt><dd>${num(info.product_count ?? summary.product_count)}</dd></div><div><dt>Issue groups</dt><dd>${num(issueTotal())}</dd></div><div><dt>Source type</dt><dd>${esc(kind)}</dd></div><div><dt>Analysis date</dt><dd>${fmtDate(state.data.analyzed_at)}</dd></div>${summary.date_range?.start?`<div><dt>Review period</dt><dd>${fmtDate(summary.date_range.start)} – ${fmtDate(summary.date_range.end)}</dd></div>`:''}${links.slice(0,5).map(([name,url])=>`<div><dt>${esc(name)}</dt><dd><a class="source-link" href="${esc(safeUrl(url))}" target="_blank" rel="noopener noreferrer">${esc(url)}</a></dd></div>`).join('')}</dl></div></section><section class="panel"><div class="panel-head"><h2>How to interpret this data</h2></div><div class="panel-body"><p class="eval-note">${provenanceText(dataset)}</p><p class="eval-note">Complaint frequency is measured within the available feedback. It does not estimate a defect rate across all sold products.</p><p class="eval-note">Real review text can contain mistakes, sarcasm and unverified allegations. Product names, brands and timestamps are used only when provided by the source.</p><p class="eval-note">${dataset.kind==='synthetic'?'This scenario is reserved for repeatable workflow checks. It is not empirical evidence of business outcomes.':'The dataset is an observational review sample. Independent priority annotations and an enterprise pilot remain necessary to validate operational outcomes.'}</p><button class="text-button" data-go="evidence">Read original reviews ${icon('chevron-right')}</button></div></section></div>
 ${notes.length?`<section class="panel subsection"><div class="panel-head"><h2>Dataset provenance</h2></div><div class="panel-body"><dl class="definition-list">${notes.slice(0,18).map(([name,value])=>`<div><dt>${esc(name)}</dt><dd>${esc(value)}</dd></div>`).join('')}</dl><details><summary>View complete source metadata</summary><pre class="code-block">${esc(JSON.stringify(meta,null,2))}</pre></details></div></section>`:''}
 <section class="panel dataset-list"><div class="panel-head"><div><h2>Available datasets</h2><p>Select a corpus to analyze or import your own feedback</p></div><button class="text-button" id="source-import">Import feedback ${icon('plus')}</button></div>${state.datasets.map(item=>`<div class="dataset-row"><div><h3>${esc(item.name)}</h3><p>${num(item.row_count)} records · ${item.kind==='synthetic'?'Fictional scenario':publicData(item)?'Public reviews':'Imported feedback'}</p></div><button class="button secondary" data-dataset="${esc(item.id)}" ${item.id===state.dataset?'disabled':''}>${item.id===state.dataset?'Active dataset':'Open dataset'}</button></div>`).join('')}</section>`;
 $('#source-import').onclick=()=>$('#import-dialog').showModal();
}
async function openIssue(id) {
 const request=++state.drawerRequest,dataset=state.dataset;
 $('#issue-content').innerHTML='<div class="drawer-header"><div class="modal-header"><h2 id="issue-title">Loading issue</h2><button class="close" id="close-issue" aria-label="Close issue">×</button></div></div><div class="loading-table"><div class="spinner"></div>Retrieving the evidence trace</div>';
 $('#close-issue').onclick=()=>$('#issue-dialog').close();if(!$('#issue-dialog').open)$('#issue-dialog').showModal();
 try {
  const response=await api('/api/issue?'+query({dataset,id}));
  if(request!==state.drawerRequest||dataset!==state.dataset||!$('#issue-dialog').open)return;
  const issue=response.item || response.issue || response;state.cache.set(issue.id,issue);renderIssueDetail(issue,dataset,request);
 }catch(error){if(request===state.drawerRequest){$('#issue-content').innerHTML=`<div class="drawer-header"><div class="modal-header"><h2 id="issue-title">Issue unavailable</h2><button class="close" id="close-issue" aria-label="Close issue">×</button></div></div>${empty('Could not retrieve this issue',error.message)}`;$('#close-issue').onclick=()=>$('#issue-dialog').close();}}
}
function renderIssueDetail(issue,dataset,request) {
 const workflow=issue.workflow || {},evidence=issue.evidence || [],total=issue.evidence_count ?? evidence.length,explanations=Array.isArray(issue.explanation)?issue.explanation:[issue.explanation || ''];
 $('#issue-content').innerHTML=`<header class="drawer-header"><div class="modal-header"><div><div class="drawer-heading-meta"><span>Priority rank ${num(issue.rank)}</span>${badge(issue.tier)}</div><h2 id="issue-title">${esc(issue.title)}</h2><div class="drawer-meta">${esc(issue.product_name || issue.product_id)}${issue.brand?' / '+esc(issue.brand):''}</div></div><button class="close" id="close-issue" aria-label="Close issue">×</button></div><div class="drawer-tabs" role="group" aria-label="Issue detail view"><button type="button" class="active" aria-pressed="true" data-detail-view="summary">Priority summary</button><button type="button" aria-pressed="false" data-detail-view="evidence">Source evidence</button><button type="button" aria-pressed="false" data-detail-view="decision">Record decision</button></div></header><div class="drawer-content"><div class="detail-section" data-detail-section="summary"><div class="drawer-score"><div><strong>${num(issue.priority_score,1)}<small> /100</small></strong><br><span>Policy priority score</span></div><div><span>${num(issue.complaint_count)} complaint records<br>${num(issue.product_feedback_count)} reviews for this product<br>${pct(issue.evidence_completeness)} metadata completeness</span></div></div>
 ${issue.safety_override?'<div class="safety-note"><strong>Safety language requires verification.</strong> A source report triggered the explicit safety floor. Review the text and investigate the allegation before deciding on an action.</div>':''}
 <h3>Score contributions</h3>${factorBars(issue,Math.max(30,...Object.values(issue.factors || {}).map(factor=>Number(factor.contribution || 0))))}<div class="score-equation">Base ${num(issue.base_score,2)} + safety adjustment ${num(issue.safety_adjustment,2)} = <strong>${num(issue.priority_score,2)}</strong></div>
 <h3>Evidence behind the priority</h3>${explanations.filter(Boolean).map(text=>`<p>${esc(text)}</p>`).join('')}<h3>Suggested next action</h3><p>${esc(issue.recommended_action || 'Review the underlying evidence and record an appropriate action.')}</p>
 </div><div class="detail-section hidden" data-detail-section="evidence"><div class="drawer-section-label"><h3>Source evidence</h3><span id="issue-evidence-count">${num(Math.min(evidence.length,8))} of ${num(total)} records</span></div><div id="issue-evidence-list">${evidence.slice(0,8).map(record=>evidenceCard(record,true)).join('')}</div>${total>8?'<button class="button secondary full-width" id="more-evidence">Load more evidence</button>':''}<p class="secondary-text">Evidence includes contextual mentions. Complaint totals count negative or safety-related records.</p>
 </div><section class="workflow-section detail-section hidden" data-detail-section="decision"><h3>Record an investigation</h3><p>Keep ownership, follow-up and the reason for this decision with the issue.</p><form id="workflow-form"><div class="form-grid"><div><label class="field-label" for="workflow-status">Status</label><select id="workflow-status">${['open','reviewing','assigned','resolved','dismissed'].map(status=>`<option value="${status}" ${workflow.status===status?'selected':''}>${pretty(status)}</option>`).join('')}</select></div><div><label class="field-label" for="workflow-date">Due date</label><input type="date" id="workflow-date" value="${esc(workflow.due_date || '')}"></div></div><label class="field-label" for="workflow-owner">Owner</label><input type="text" id="workflow-owner" value="${esc(workflow.owner || '')}" placeholder="Team or person responsible" maxlength="160"><label class="field-label" for="workflow-note">Decision notes</label><textarea id="workflow-note" maxlength="3000" placeholder="Evidence checked, action requested, or reason for closing this issue">${esc(workflow.note || '')}</textarea><div id="workflow-feedback" class="workflow-feedback" role="alert"></div><div class="save-row"><button class="button primary" type="submit">Save decision</button><span>Saved to this workspace’s audit trail</span></div></form></section></div>`;
 $('#close-issue').onclick=()=>$('#issue-dialog').close();
 document.querySelectorAll('[data-detail-view]').forEach(button=>button.onclick=()=>{
  document.querySelectorAll('[data-detail-view]').forEach(tab=>{tab.classList.toggle('active',tab===button);tab.setAttribute('aria-pressed',tab===button?'true':'false');});
  document.querySelectorAll('[data-detail-section]').forEach(section=>section.classList.toggle('hidden',section.dataset.detailSection!==button.dataset.detailView));
  $('#issue-dialog').scrollTop=0;
 });
 let offset=Math.min(evidence.length,8);
 if($('#more-evidence'))$('#more-evidence').onclick=async()=>{
  const button=$('#more-evidence');button.disabled=true;button.textContent='Loading evidence…';
  try {
   const result=await api('/api/evidence?'+query({dataset,issue:issue.id,offset,limit:12}));
   if(request!==state.drawerRequest||!$('#issue-dialog').open)return;
   $('#issue-evidence-list').insertAdjacentHTML('beforeend',result.records.map(record=>evidenceCard(record,true)).join(''));offset+=result.records.length;$('#issue-evidence-count').textContent=num(offset)+' of '+num(result.total)+' records';
   if(offset>=result.total)button.remove();else{button.disabled=false;button.textContent='Load more evidence';}
  }catch(error){button.disabled=false;button.textContent='Load more evidence';toast(error.message);}
 };
 $('#workflow-form').onsubmit=async event=>{
  event.preventDefault();const button=event.currentTarget.querySelector('button[type=submit]');button.disabled=true;button.textContent='Saving decision…';$('#workflow-feedback').textContent='';
  try {
   await api('/api/workflow',{dataset_id:dataset,issue_id:issue.id,status:$('#workflow-status').value,owner:$('#workflow-owner').value.trim(),due_date:$('#workflow-date').value,note:$('#workflow-note').value.trim()});
   if(request===state.drawerRequest)$('#issue-dialog').close();await loadDashboard();toast('Decision saved. The action tracker and audit trail are updated.');
  }catch(error){$('#workflow-feedback').textContent=error.message;button.disabled=false;button.textContent='Save decision';}
 };
}

async function renderEvaluation(){
  $('#view').innerHTML='<div class="empty">Loading measured results…</div>';
  if(!state.metrics)state.metrics=await api('/api/evaluation');
  if(state.page!=='evaluation')return;
  const m=state.metrics['metrics.json'];
  if(!m){$('#view').innerHTML='<div class="empty">Run scripts/evaluate.py to generate reproducible metrics.</div>';return;}
  const s=m.sentiment,p=m.external_priority,review=state.metrics['metrics_review_sentiment.json'];
  const model=s.methods.tfidf_logistic_regression;
  const names={majority_class:'Majority class',domain_lexicon_rules:'Domain lexicon rules',tfidf_logistic_regression:'TF-IDF + logistic regression',rating_rule_baseline:'Rating rule baseline',electronics_review_tfidf:'Electronics review classifier'};
  function metricTable(methods,ranking=false){return `<div class="table-wrap"><table class="evaluation-table"><thead><tr><th>Method</th><th>Accuracy</th><th>Macro precision</th><th>Macro recall</th><th>Macro F1</th>${ranking?'<th>NDCG@10</th>':''}</tr></thead><tbody>${Object.entries(methods).map(([k,v])=>`<tr><td>${names[k]||esc(k)}</td><td>${pct(v.accuracy)}</td><td>${num(v.macro_precision,3)}</td><td>${num(v.macro_recall,3)}</td><td><strong>${num(v.macro_f1,3)}</strong></td>${ranking?`<td>${num(p.ranking[k==='majority_class'?'tied_majority_ndcg_at_10':k==='rating_rule_baseline'?'rating_ndcg_at_10':'tfidf_ndcg_at_10'].mean,3)}</td>`:''}</tr>`).join('')}</tbody></table></div>`;}
  $('#view').innerHTML=`<div class="callout"><strong>Separate tasks, separate evidence.</strong> Review sentiment uses star-derived weak labels. Aspect sentiment uses annotated opinion targets. Accessibility priorities evaluate a separate ranking task. None of these scores measures enterprise issue-priority accuracy.</div>
  <div class="eval-grid"><section class="stat"><div class="stat-label">${review?'Electronics review macro F1':'Laptop sentiment macro F1'}</div><div class="metric-number">${num(review?review.methods.electronics_review_tfidf.macro_f1:model.macro_f1,3)}</div><div class="eval-note">${review?`${num(review.test_reviews)} held-out reviews across ${num(review.test_products)} products<br>Star-derived weak sentiment labels`:`TF-IDF model, ${s.test_aspects_used} held-out aspect terms`}</div></section><section class="stat"><div class="stat-label">Gold-aspect sentiment macro F1</div><div class="metric-number">${num(model.macro_f1,3)}</div><div class="eval-note">${s.test_aspects_used} held-out laptop aspect terms<br>95% bootstrap interval ${model.bootstrap.macro_f1_percentile_95.map(v=>num(v,3)).join('–')}</div></section><section class="stat"><div class="stat-label">External priority NDCG@10</div><div class="metric-number">${num(p.ranking.tfidf_ndcg_at_10.mean,3)}</div><div class="eval-note">Text model, five held-out ranking pools<br>Rating baseline: ${num(p.ranking.rating_ndcg_at_10.mean,3)}</div></section></div>
  ${review?`<section class="panel subsection"><div class="panel-head"><div><h2>Electronics review sentiment</h2><p>${num(review.train_reviews)} training reviews · ${num(review.test_reviews)} held-out reviews · product-separated split</p></div></div>${metricTable(review.methods)}<div class="panel-body"><p class="eval-note">Ratings 1–2 supply negative labels, 3 neutral and 4–5 positive. Ratings, product IDs, brands and reviewer identifiers are excluded from model inputs. No product or normalized text overlaps the held-out split. These are weak labels rather than independent sentiment annotations.</p><p class="eval-note">This review classifier handles general-experience fallback. Extracted aspect mentions use the separate aspect model below. Neutral-class F1 is ${num(review.methods.electronics_review_tfidf.per_class.neutral.f1,3)}, indicating a remaining weakness hidden by overall accuracy.</p></div></section>`:''}
  <section class="panel subsection"><div class="panel-head"><div><h2>Aspect sentiment on real laptop reviews</h2><p>SemEval 2014 · official held-out test · 3 sentiment classes</p></div></div>${metricTable(s.methods)}<div class="panel-body"><p class="eval-note">${esc(s.conflict_handling)} One exact train/test sentence overlap was removed from training. These experiments use gold aspect locations; they do not measure end-to-end aspect extraction. The frozen laptop model reaches macro F1 ${num(s.cross_domain_restaurants.macro_f1,3)} on restaurant aspects, showing domain shift. ${modelInfo().learned?'The dashboard uses the trained sentiment model with automatically detected aspect spans and explicit guards. These gold-aspect metrics do not establish full dashboard extraction or priority accuracy.':'This dataset was analyzed using text rules. The trained classifier results shown here are a separate benchmark.'}</p></div></section>
  <section class="panel" style="margin-top:22px"><div class="panel-head"><div><h2>Independent priority labels</h2><p>Accessibility Rank · ${p.unique_normalized_texts} unique app reviews · stratified 5-fold cross-validation</p></div></div>${metricTable(p.methods,true)}<div class="panel-body"><p class="eval-note"><strong>The rating baseline performs better than the text model.</strong> This is a result to investigate, not evidence that the text model is the best approach. Six duplicate reviews were removed before splitting. The labels concern app accessibility, not laptop defects.</p></div></section>
  <section class="panel" style="margin-top:22px"><div class="panel-head"><h2>Reproducibility and scope</h2></div><div class="panel-body"><p class="eval-note">Seed ${m.random_seed}. Python ${esc(m.runtime.python)}, ${esc(m.runtime.system)} ${esc(m.runtime.machine)}. Training transformations fit only on training data. Full predictions, confusion matrices, source provenance, sensitivity checks and timings are in the project’s artifacts directory.</p><p class="eval-note">Run <code>python scripts/evaluate.py</code> in the project environment to reproduce the experiments. Runtime measurements describe this local implementation, not a production throughput guarantee.</p><div id="benchmark-details"></div></div></section>`;
  const scale=m.performance;
  const current=state.metrics['metrics_v2_real_corpus.json'];
  if(current)$('#benchmark-details').innerHTML=`<h3>Current trained-model pipeline</h3><div class="table-wrap"><table><thead><tr><th>Real reviews</th><th>Products</th><th>Engine execution</th><th>Peak process memory</th></tr></thead><tbody><tr><td>${num(current.source_rows)}</td><td>${num(current.summary.product_count)}</td><td>${num(current.elapsed_seconds,2)} s</td><td>${num(current.peak_process_rss_mib,1)} MiB</td></tr></tbody></table></div><p class="eval-note">${esc(current.timing_scope)} This workload includes review-model training records. It measures processing capacity for one local run, not 100,500 held-out predictions or business-priority accuracy.</p>`;
  if(scale)$('#benchmark-details').insertAdjacentHTML('beforeend',`<details class="source-detail"><summary>Earlier rule-pipeline timing</summary><div class="table-wrap"><table><thead><tr><th>Generated records</th><th>Analysis time</th><th>Records / second</th><th>Peak process memory</th></tr></thead><tbody>${scale.map(b=>`<tr><td>${num(b.unique_records)}</td><td>${num(b.elapsed_seconds,3)} s</td><td>${num(b.records_per_second)}</td><td>${num(b.peak_process_rss_mib,1)} MiB</td></tr>`).join('')}</tbody></table></div><p class="eval-note">Historical rule-pipeline baseline on generated data. This timing excludes import and disk I/O and must not be treated as throughput of the current trained-model pipeline.</p></details>`);
  const application=state.metrics['real_corpus_benchmark.json'];
  if(application?.pipeline?.review_model_metadata && application.summary?.product_count===current?.summary?.product_count)$('#benchmark-details').insertAdjacentHTML('afterbegin',`<h3>Complete application run</h3><p class="eval-note"><strong>${num(application.summary.input_records)} real reviews</strong> imported, analyzed and persisted in SQLite in <strong>${num(application.total_seconds,2)} seconds</strong>. All ${num(application.evidence_rows_persisted)} evidence links remain stored. The dashboard response contains a paginated preview and is ${num(application.dashboard_bytes/1024,1)} KiB. Single local run, with no concurrent-user load test.</p>`);
  const endToEnd=state.metrics['api_scale_check.json'];
  if(endToEnd)$('#benchmark-details').insertAdjacentHTML('beforeend',`<p class="eval-note"><strong>Earlier application baseline:</strong> ${num(endToEnd.dataset.input_records)} generated records imported, analyzed and stored in SQLite in ${num(endToEnd.timings_seconds.import_start_to_dashboard_decoded,3)} seconds through the local API. The dashboard response was ${num(endToEnd.payload_bytes.dashboard_response/1024,1)} KiB; the complete evidence export retained all ${num(endToEnd.evidence_storage.full_export_evidence_rows)} records. This single run used seven issue groups and no concurrent users.</p>`);
}

function renderMethod() {
 const info=modelInfo(),config=info.config,weights=(state.data.config || {}).weights || config.weights || {},model=config.model_metadata || {},reviewModel=config.review_model_metadata || {},counts=state.data.summary?.sentiment_decision_counts || {};
 $('#view').innerHTML=`<div class="callout model-banner"><strong>Active pipeline: ${esc(info.title)}.</strong> ${esc(config.sentiment_method || 'Issue mentions are evaluated using the sentiment method recorded with this dataset.')}</div><div class="method-grid"><section class="panel method-copy"><h3>From customer review to action</h3><ol><li>Validate source records, preserve provenance and suppress exact duplicates within each product.</li><li>Identify product aspects and their supporting text using the issue taxonomy.</li><li>${info.learned?'Apply the trained TF-IDF logistic-regression sentiment model to detected aspect contexts. Disclosed negation, failure, positive-wording and safety guards handle explicit wording.':'Apply lexical sentiment, local negation and safety cues to the detected issue context.'}</li><li>Aggregate issue evidence by product, calculate six score contributions and apply the disclosed safety adjustment.</li><li>Present a ranked queue, source evidence and baseline comparisons. A person records and approves the next action.</li></ol><h3>Priority formula</h3><div class="formula">Base = 100 × Σ(wⱼ × xⱼ)<br>Priority = max(Base, Safety floor)</div><p>Factors range from 0 to 1. Weights are normalized to sum to 1. Explicit unnegated safety wording sets a issue-priority floor of 95. The result is a policy score, not a calibrated probability.</p><h3>Factor definitions</h3><dl class="definition-list"><div><dt>Severity</dt><dd>Category severity prior and explicit impact cues.</dd></div><div><dt>Prevalence</dt><dd>Complaint records divided by unique product feedback.</dd></div><div><dt>Growth</dt><dd>Positive movement across two adjacent 14-day windows.</dd></div><div><dt>Negative share</dt><dd>Negative records divided by all mentions of the aspect.</dd></div><div><dt>Completeness</dt><dd>Availability of useful source metadata.</dd></div><div><dt>Customer reach</dt><dd>Distinct complaining customers divided by identified product reviewers.</dd></div></dl></section><div class="stack"><section class="panel method-copy"><h3>Priority weights</h3><p>Set the relative importance of each factor. Recalculation applies the policy to every record in this dataset.</p><form id="weights-form">${Object.entries(weights).map(([key,value])=>`<div class="weight-row"><label for="weight-${esc(key)}">${esc(labels[key] || pretty(key))}</label><input type="range" id="weight-${esc(key)}" data-weight="${esc(key)}" min="0" max="100" step="1" value="${Math.round(value*100)}"><output>${Math.round(value*100)}</output></div>`).join('')}<div class="weight-actions"><button class="button primary" type="submit">Recalculate priorities</button><button class="button secondary" id="reset-weights" type="button">Reset defaults</button></div></form><p class="method-warning">Weights express a decision policy. Changing them does not establish which choice is correct for a business. Validate the rubric with domain reviewers and retain the evidence behind each decision.</p></section><section class="panel method-copy"><h3>Aspect model and deployment</h3><dl class="definition-list"><div><dt>Active method</dt><dd>${esc(config.sentiment_backend || info.title)}</dd></div>${model.name?`<div><dt>Model</dt><dd>${esc(model.name)}</dd></div>`:''}${model.training_source?`<div><dt>Training source</dt><dd>${esc(typeof model.training_source==='string'?model.training_source:JSON.stringify(model.training_source))}</dd></div>`:''}${model.training_examples?`<div><dt>Training examples</dt><dd>${num(model.training_examples)}</dd></div>`:''}<div><dt>Aspect extraction</dt><dd>${esc(config.aspect_method || 'Domain taxonomy and clause context')}</dd></div></dl><p>${esc(model.evaluation_boundary || 'Gold-aspect sentiment benchmark results measure polarity with known aspect spans. They do not measure full issue extraction or enterprise-priority accuracy.')}</p>${Object.keys(counts).length?`<h3>Sentiment decisions in this run</h3>${Object.entries(counts).map(([method,count])=>`<div class="coverage-row"><span>${esc(sentimentMethods[method] || pretty(method))}</span><strong>${num(count)}</strong></div>`).join('')}`:''}<p class="secondary-text">Text-model class scores are uncalibrated. Safety language is an allegation to verify. Evidence completeness is metadata coverage.</p><button class="text-button" data-go="evaluation">Open model evaluation ${icon('chevron-right')}</button></section>${Object.keys(reviewModel).length?`<section class="panel method-copy"><h3>General review sentiment model</h3><p>This separate model handles reviews without a detected product aspect. Aspect-specific mentions keep the aspect model above.</p><dl class="definition-list"><div><dt>Model</dt><dd>${esc(reviewModel.name || 'Electronics review TF-IDF classifier')}</dd></div><div><dt>Training source</dt><dd>${esc(typeof reviewModel.training_source==='string'?reviewModel.training_source:'Historical Amazon Electronics reviews')}</dd></div>${reviewModel.training_examples?`<div><dt>Training examples</dt><dd>${num(reviewModel.training_examples)}</dd></div>`:''}<div><dt>Training labels</dt><dd>Star ratings: 1–2 negative, 3 neutral, 4–5 positive. These are weak labels, not independent sentiment annotations.</dd></div></dl><p>Products are separated between training and held-out evaluation. Classification of rating-derived labels does not establish accuracy of aspect extraction or business priorities.</p></section>`:''}</div></div>`;
 document.querySelectorAll('[data-weight]').forEach(input=>input.oninput=()=>input.nextElementSibling.value=input.value);
 $('#weights-form').onsubmit=event=>{event.preventDefault();const next=Object.fromEntries([...document.querySelectorAll('[data-weight]')].map(input=>[input.dataset.weight,Number(input.value)]));if(!Object.values(next).some(Boolean))return toast('Set at least one weight above zero.');rerun({weights:next});};
 $('#reset-weights').onclick=()=>rerun({weights:{severity:.30,frequency:.25,trend:.10,negative_sentiment:.10,evidence_completeness:.15,customer_reach:.10}});
}
function openExport() {
 if(!state.data)return;
 const brands=overview().brands || [];
 $('#export-brand').innerHTML='<option value="">All brands</option>'+brands.map(brand=>`<option value="${esc(brand)}">${esc(brand)}</option>`).join('');$('#export-dialog').showModal();
}
async function init() {
 hydrateIcons();
 $('.brand').onclick=event=>{event.preventDefault();selectPage('overview');};
 document.querySelectorAll('.nav').forEach(button=>button.onclick=()=>selectPage(button.dataset.page));
 document.querySelectorAll('[data-close]').forEach(button=>button.onclick=()=>$('#'+button.dataset.close).close());
 $('#issue-dialog').addEventListener('close',()=>state.drawerRequest++);
 $('#help-button').onclick=()=>selectPage('method');$('#source-details').onclick=()=>selectPage('sources');$('#import-button').onclick=()=>$('#import-dialog').showModal();$('#export-button').onclick=openExport;
 document.querySelectorAll('[data-format]').forEach(button=>button.onclick=()=>{window.location.href='/api/export?'+query({dataset:state.dataset,format:button.dataset.format,brand:$('#export-brand').value});$('#export-dialog').close();toast('Preparing the selected export. Large evidence bundles may take a moment.');});
 $('#dataset-select').onchange=event=>changeDataset(event.target.value);
 $('#csv-file').onchange=event=>{$('#file-label').textContent=event.target.files[0]?.name || importLimitText();$('#import-error').textContent='';};
 $('#confirm-import').onclick=async()=>{
  const file=$('#csv-file').files[0],button=$('#confirm-import');$('#import-error').textContent='';
  if(!file){$('#import-error').textContent='Choose a CSV file to import.';return;}
  const max=Number(state.health.max_import_bytes || 25*1024*1024);
  if(file.size>max){$('#import-error').textContent=`This file is ${num(file.size/1048576,1)} MB. The current import limit is ${num(max/1048576)} MB.`;return;}
  if(!file.size){$('#import-error').textContent='The selected file is empty. Choose a CSV with a header and feedback records.';return;}
  button.disabled=true;button.textContent='Importing records…';
  try {
   const result=await api('/api/import',{name:$('#import-name').value.trim() || file.name,csv:await file.text()});
   $('#import-dialog').close();await loadDatasets(result.dataset_id);await changeDataset(result.dataset_id);toast('Feedback imported. The dataset is available in your workspace.');
  }catch(error){$('#import-error').textContent=error.message;}finally{button.disabled=false;button.textContent='Import & analyze';}
 };
 selectPage(location.hash.slice(1) || 'overview');
 try {
  try {state.health=await api('/api/health');$('#file-label').textContent=importLimitText();}catch{}
  await loadDatasets();await loadDashboard();localStorage.setItem('signaldesk.ui.version','2');
 }catch(error){setLoading(false);$('#system-state').textContent='Needs attention';$('#view').innerHTML=empty('Workspace unavailable',error.message,true);$('#retry-page').onclick=init;}
}
function importLimitText(){return `Up to ${num(state.health.max_import_rows || 50000)} records · ${num((state.health.max_import_bytes || 25*1024*1024)/1048576)} MB`;}
init();
