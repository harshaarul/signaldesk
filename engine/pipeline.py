"""Deterministic, auditable feedback analysis.

Version 2 runs a trained TF-IDF sentiment classifier in sparse batches, with
automatic electronics aspect extraction and disclosed safety/negation guards.
Business priority remains an auditable policy, not a calibrated risk predictor.
"""
from __future__ import annotations
import hashlib
import math
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

VERSION = '2.0.0'
DEFAULT_WEIGHTS = {'severity': .30, 'frequency': .25, 'trend': .10,
                   'negative_sentiment': .10, 'evidence_completeness': .15,
                   'customer_reach': .10}
ASPECTS = {
    'battery': (r'\bbatter(?:y|ies)\b|\bcharge (?:lasts?|drains?)\b', .70, 'Battery reliability'),
    'charging': (r'\bcharg(?:er|ers|ing)\b|\bpower adapter\b|\bpower cord\b|\busb.c port\b|\bwon.t charge\b', .65, 'Charging and power'),
    'thermal': (r'\boverheat\w*\b|\btoo hot\b|\bheat(?:ing)?\b|\bhot to touch\b|\bfan\b', .75, 'Thermal behavior'),
    'display': (r'\bscreen\b|\bdisplay\b|\bmonitor\b|\bpixels?\b', .45, 'Display quality'),
    'keyboard': (r'\bkeyboard\b|\bkeys?\b|\btrackpad\b|\btouchpad\b', .40, 'Keyboard and input'),
    'performance': (r'\bperformance\b|\bslow\b|\bfreez\w*\b|\bcrash\w*\b|\blag\w*\b|\bboot\w*\b|\bprocessor\b|\bram\b', .55, 'Performance and stability'),
    'connectivity': (r'\bwi.?fi\b|\bbluetooth\b|\bnetwork\b|\binternet\b|\bdisconnect\w*\b', .45, 'Connectivity'),
    'audio': (r'\bspeakers?\b|\baudio\b|\bmicrophone\b|\bsound\b', .30, 'Audio quality'),
    'build_quality': (r'\bhinge\w*\b|\bcasing\b|\bchassis\b|\bscratch\w*\b|\bdent\w*\b|\bplastic\b|\bcosmetic\b', .25, 'Build and cosmetic quality'),
    'delivery': (r'\bdeliver\w*\b|\bshipping\b|\bpackage\b|\bpackaging\b|\bshipment\b', .25, 'Delivery and packaging'),
    'support': (r'\bsupport\b|\bcustomer service\b|\bwarranty\b|\brefund\b|\bservice cent(?:er|re)\b', .40, 'Support and warranty'),
    'pricing': (r'\bprice\b|\bexpensive\b|\boverpriced\b|\bvalue\b|\bcost\b', .20, 'Price and value'),
    'camera': (r'\bcameras?\b|\blens\b|\bphotos?\b|\bpictures?\b|\bimage quality\b|\bfocus\b', .40, 'Camera and image quality'),
    'storage': (r'\b(?:memory|sd|micro.?sd) card\b|\bstorage\b|\bhard drive\b|\bssd\b|\bdisk\b|\bfile transfer\b', .55, 'Storage and data access'),
    'navigation': (r'\bgps\b|\bnavigation\b|\bsatellite\b|\bdirections\b|\bmaps?\b', .50, 'Navigation and positioning'),
    'setup': (r'\bsetup\b|\bset.up\b|\binstallation\b|\binstall\w*\b|\binstructions\b|\bmanual\b', .30, 'Setup and usability'),
    'durability': (r'\bdurab\w*\b|\blasted\b|\blifespan\b|\bbroke\b|\bstopped working\b', .55, 'Product durability'),
    'general_experience': (r'(?!)', .40, 'General product experience'),
    'software': (r'\bsoftware\b|\boperating system\b|\bwindows\b|\bupdate\b|\bapp\b|\bbloatware\b', .40, 'Software experience'),
}
COMPILED_ASPECTS = {key: re.compile(value[0], re.I) for key, value in ASPECTS.items()}
SAFETY_RE = re.compile(r'\b(?:smok(?:e|ed|ing)|sparks?|sparked|sparking|fire|melt\w*|explod\w*|explosion|swoll(?:en|ing)|swelling|bulg\w*|electric shock|burn(?:ed|t|ing)|leak(?:ed|ing)? acid)\b', re.I)
NEGATIVE_RE = re.compile(r'\b(?:bad|poor|terrible|awful|worst|broken|fail\w*|defect\w*|fault\w*|dead|unusable|problem\w*|issue\w*|disappoint\w*|annoy\w*|unreliable|slow|sluggish|lag\w*|freez\w*|crash\w*|drain\w*|overheat\w*|disconnect\w*|flicker\w*|scratch\w*|dent\w*|stuck|unresponsive|late|delay\w*|expensive|overpriced|refund|rattle\w*|noisy|loose|damaged|short|dim|weak|tinny|horrible)\b|\btoo hot\b|\b(?:lasts?|dies?) (?:only |after )?(?:one|two|three|[1-3]) (?:hours?|hrs?|minutes?)\b|\b(?:won.t|doesn.t|can.t|cannot|not) (?:work|charg|connect|respond|start|boot)\w*|\b(?:does not|doesn.t|won.t|cannot|can.t) (?:hold a? ?charge|last)\b|\bstopped (?:working|charging)\b', re.I)
POSITIVE_RE = re.compile(r'\b(?:good|great|excellent|amazing|beautiful|bright|clear|fast|smooth|responsive|reliable|love|perfect|comfortable|happy|sturdy|quiet|helpful|affordable|impressive|fantastic|flawless)\b|\bworks? (?:well|fine|perfectly)\b|\b(?:lasts?|lasting) (?:all day|(?:eight|nine|ten|1[0-9]|[8-9]) hours?)\b', re.I)
NEGATION_RE = re.compile(r"\b(?:no|not|never|without|isn['’]?t|wasn['’]?t|don['’]?t|doesn['’]?t)\b", re.I)


def _negated(text, start):
    """Local three-token scope; transparent limitation documented in report."""
    before = text[:start]
    # Scope resets at contrast and punctuation. A preceding 'not only' is not denial.
    scope = re.split(r'[,;.!?]|\b(?:but|however|although|yet)\b', before, flags=re.I)[-1]
    words = re.findall(r"[\w’']+", scope)[-3:]
    return bool(NEGATION_RE.search(' '.join(words))) and 'not only' not in ' '.join(words).lower()


def _safety(text):
    return [m.group(0).lower() for m in SAFETY_RE.finditer(text) if not _negated(text, m.start())]


def _sentiment(text):
    negatives, positives = [], []
    for m in NEGATIVE_RE.finditer(text):
        if _negated(text, m.start()):
            positives.append('negated ' + m.group(0))
        else:
            negatives.append(m.group(0))
    for m in POSITIVE_RE.finditer(text):
        if _negated(text, m.start()):
            negatives.append('negated ' + m.group(0))
        else:
            positives.append(m.group(0))
    danger = _safety(text)
    if danger:
        negatives += danger
    # Safety and explicit complaint indicators take precedence within a clause.
    label = 'negative' if negatives else ('positive' if positives else 'neutral')
    return label, {'negative_cues': negatives, 'positive_cues': positives}


def _clauses(text):
    return [x.strip(' ,:') for x in re.split(r'[.!?;]+|\b(?:but|however|whereas|although|while|and)\b', text, flags=re.I) if x.strip(' ,:')]


def _date(value):
    if not value or not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace('Z', '+00:00'))
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    except (ValueError, TypeError):
        return None


def _finite(value):
    try:
        n = float(value)
        return n if math.isfinite(n) and n >= 0 else None
    except (TypeError, ValueError):
        return None


def _normalized(text):
    return re.sub(r'\W+', ' ', text.casefold()).strip()


def _severity(aspect, evidence):
    if any(x['safety'] for x in evidence):
        return 1.0
    base = ASPECTS.get(aspect, ('', .5, ''))[1]
    if any(re.search(r'\bunusable|\bdead|\bwon.t (?:start|boot)|\bdata loss|\bcannot (?:work|boot)', x['text'], re.I) for x in evidence if x['sentiment'] == 'negative'):
        return max(base, .85)
    return base


def _action(aspect, safety, tier):
    if safety:
        return 'Escalate promptly for human safety verification. Confirm the exact affected model and circumstances: a review may describe another product or misuse. Request supporting evidence and a documented brand response. Any product restriction requires authorized human review.'
    specific = {
        'battery': 'Request battery diagnostics and affected batch details; ask the brand for a root-cause investigation and corrective-action plan.',
        'charging': 'Request charger/port diagnostics and batch details; confirm a repair or replacement response with the brand.',
        'thermal': 'Investigate temperature and cooling behavior using verified diagnostics and usage conditions.',
        'display': 'Collect display diagnostics and affected serial/batch details; review repair or replacement options.',
        'delivery': 'Review shipment dates and packaging evidence with the fulfilment team.',
        'support': 'Review unresolved cases and service response times with the support owner.',
    }
    return specific.get(aspect, 'Review representative cases with the responsible team and brand; agree on an owner, verification steps and a corrective-action response.')


# A safety escalation needs an incident phrase with a product/body target.
# Isolated 'fire', 'burn', 'bulge' and 'explosion' are intentionally insufficient.
_PRODUCT = r'(?:batter(?:y|ies)|charger|(?:power )?adapter|power supply|power cord|cord|cable|wire|wiring|plug|outlet|socket|connector|device|laptop|computer|phone|tablet|unit|keyboard|speaker|headphones?|earbuds?|it)'
_PHYSICAL_PART = r'(?:batter(?:y|ies)|charger|adapter|casing|plastic|insulation|cord|cable|wire|wiring|plug|outlet|socket|connector|port|device|laptop|phone)'
_INCIDENT_PATTERNS = [
    re.compile(r'\b'+_PRODUCT+r'\s+(?:(?:suddenly|actually|literally|just|nearly|almost)\s+)?(?:caught|catching|catches)\s+(?:on\s+)?fire\b',re.I),
    re.compile(r'\b'+_PRODUCT+r'\s+(?:(?:was|is|went)\s+on\s+fire|(?:burst|bursts)\s+into\s+flames)\b',re.I),
    re.compile(r'\b'+_PRODUCT+r'\s+(?:(?:suddenly|actually|literally|just)\s+)?(?:smoked|sparked|exploded)\b',re.I),
    re.compile(r'\b'+_PRODUCT+r'\s+(?:started|began|kept|was|is)\s+(?:to\s+)?(?:smok(?:e|ing)|spark(?:ing)?|explod(?:e|ing))\b',re.I),
    re.compile(r'\b'+_PRODUCT+r'\s+(?:emitted|emits|emitting|produced|produces)\s+(?:thick |black |white )?(?:smoke|sparks)\b',re.I),
    re.compile(r'\b(?:smoke|sparks)\s+(?:(?:started|was|were)\s+)?(?:coming|came|comes|pouring|poured|shooting|shot)\s+(?:out\s+)?(?:from|of)\s+(?:the |my |this |its )?'+_PRODUCT+r'\b',re.I),
    re.compile(r'\bbatter(?:y|ies)\s+(?:(?:has|had|have)\s+)?(?:(?:is|are|was|were|became|become|started|began)\s+)?(?:swollen|swelled|swelling|bulging|bulged)\b',re.I),
    re.compile(r'\b(?:swollen|swelling|bulging|exploding)\s+batter(?:y|ies)\b',re.I),
    re.compile(r'\bbatter(?:y|ies)\s+(?:leaked|leaking|leaks)\s+acid\b',re.I),
    re.compile(r'\b'+_PHYSICAL_PART+r'\s+(?:(?:casing|insulation|plastic|wire|wiring)\s+)?(?:(?:was|is|had|has|actually|started|began)\s+)?(?:melted|melting|to melt)\b',re.I),
    re.compile(r'\b(?:melted|melting)\s+'+_PHYSICAL_PART+r'\b',re.I),
    re.compile(r'\b(?:burned|burnt|burning|scalded)\s+(?:my|his|her|their|our)\s+(?:skin|hand|hands|finger|fingers|arm|leg|ear|ears)\b',re.I),
    re.compile(r'\b(?:got|received|felt|suffered|gave me|gave my \w+)\s+(?:(?:an?|the|a painful|a strong)\s+)?electric(?:al)?\s+shock\b',re.I),
]


def _safety_v2(text):
    cues=[]
    for pattern in _INCIDENT_PATTERNS:
        for match in pattern.finditer(text):
            if _negated(text,match.start()):
                continue
            prefix=re.split(r'[.!?;]|\b(?:but|however|although|yet)\b',text[:match.start()],flags=re.I)[-1][-140:]
            if re.search(r'\b(?:rather|worry|worried|worrying|prevent|avoid|without|unless)\b[^.!?;]{0,100}$',prefix,re.I):
                continue
            if re.search(r'\bif\b[^.!?;]{0,55}$',prefix,re.I):
                continue
            # Guard explicit denials inside a captured product phrase as well.
            if re.search(r'\b(?:not|never|no)\b',match.group(0),re.I):
                continue
            cues.append(match.group(0).strip())
    return sorted(set(cues),key=str.casefold)


def _segments(text):
    # Keep 'screen and keyboard are good' together, while separating predicates
    # such as 'battery is poor and screen is excellent'. No gold spans are used.
    pieces=re.split(r'[.!?;\n]+|\b(?:but|however|whereas|although|while|yet)\b',text,flags=re.I)
    result=[]
    for piece in pieces:
        parts=re.split(r'(\band\b|,)',piece,flags=re.I)
        current=parts[0]
        for position in range(1,len(parts),2):
            separator=parts[position]
            right=parts[position+1]
            predicate=bool(re.search(r'\b(?:is|are|was|were|has|have|works?|drains?|fails?|stopped|started|looks?|sounds?|lasts?|feels?|does|takes?)\b',current,re.I))
            evaluative=bool(NEGATIVE_RE.search(current) or POSITIVE_RE.search(current) or _safety_v2(current))
            right_aspect=any(p.search(right) for p in COMPILED_ASPECTS.values())
            if (predicate or evaluative) and right_aspect:
                if current.strip(' ,:'): result.append(current.strip(' ,:'))
                current=right
            else:
                current+=(' and ' if separator.lower()=='and' else ', ')+right
        if current.strip(' ,:'): result.append(current.strip(' ,:'))
    return result


def _extract_mentions(text):
    from .sentiment_model import aspect_feature
    mentions=[]
    previous=[]
    for segment in _segments(text):
        matches=[(key,pattern.search(segment)) for key,pattern in COMPILED_ASPECTS.items()]
        matches=[(key,m) for key,m in matches if m]
        # Generic durability describes the named component when one is present;
        # avoid creating a second issue for 'charger stopped working'.
        if len(matches)>1:
            matches=[(key,m) for key,m in matches if key!='durability']
        safety=_safety_v2(segment)
        if not matches and safety:
            matches=[('safety',None)]
        detection='electronics_taxonomy'
        if not matches and len(previous)==1 and re.match(r'^(?:it|this|that)\b',segment,re.I):
            matches=[(previous[0],None)];detection='explicit_pronoun_previous_aspect'
        mapped_safety={key:[cue for cue in safety if COMPILED_ASPECTS.get(key) and COMPILED_ASPECTS[key].search(cue)] for key,_ in matches}
        has_safety_target=any(mapped_safety.values())
        if safety and len(matches)>1 and not has_safety_target:
            matches.append(('safety',None))
        for aspect,match in matches:
            aspect_safety=safety if len(matches)==1 or aspect=='safety' else mapped_safety.get(aspect,[])
            term=match.group(0) if match else ('product' if aspect=='safety' else aspect.replace('_',' '))
            feature,local=aspect_feature(segment,term,match.start() if match else -1,match.end() if match else None)
            mentions.append({'aspect':aspect,'term':term,'text':segment,'local_context':local,'feature':feature,
                             'safety':bool(aspect_safety),'safety_cues':aspect_safety,'aspect_detection':detection})
        if matches: previous=list(dict.fromkeys(key for key,_ in matches))
    if not mentions:
        feature,local=aspect_feature(text,'product',-1)
        mentions.append({'aspect':'general_experience','term':'product','text':text[:2500],'local_context':local,'feature':feature,
                         'safety':False,'safety_cues':[],'aspect_detection':'general_review_fallback','model_input_text':text})
    return mentions


_FAILURE_RE=re.compile(r'\b(?:bad|poor|terrible|awful|worst|horrible|unreliable|inaccessible|broken|defective|unusable|dead|unresponsive|flicker\w*|drain\w*|overheat\w*|disconnect\w*|crash\w*|freez\w*|scratch\w*|dent\w*)\b|\b(?:not|won.t|doesn.t|cannot|can.t|does not)\s+(?:work\w*|charg\w*|connect\w*|hold (?:a )?charge|last\w*)\b|\bstopped (?:working|charging)\b|\b(?:screen|display)\s+(?:is|was|looks?|seems?)\s+(?:very |too )?(?:dim|blurry|unreadable)\b',re.I)


def _apply_sentiment(mention,prediction,backend):
    text=mention['local_context']
    rule_label,cues=_sentiment(text)
    ignored_safety=set(_safety(text))-set(_safety_v2(text))
    if backend!='rules':
        cues['negative_cues']=[c for c in cues['negative_cues'] if c not in ignored_safety]
    # Use physical safety from v2, not the legacy lexicon's broad burn/fire words.
    if mention['safety']:
        final='negative';method='safety_rule'
    elif backend=='rules':
        final=rule_label;method='legacy_lexicon'
    else:
        denial=any(_negated(text,m.start()) for m in NEGATIVE_RE.finditer(text))
        denied_safety=any(_negated(text,m.start()) for m in SAFETY_RE.finditer(text))
        positive_denied=any(_negated(text,m.start()) for m in POSITIVE_RE.finditer(text))
        failures=[m for m in _FAILURE_RE.finditer(text) if not _negated(text,m.start())]
        if (denial or denied_safety) and not cues['negative_cues']:
            final='positive' if cues['positive_cues'] else 'neutral';method='explicit_negation_guard'
        elif positive_denied:
            final='negative';method='explicit_negation_guard'
        elif failures:
            final='negative';method='explicit_failure_guard'
        elif not cues['negative_cues'] and re.search(r'\b(?:is|are|was|were|looks?|sounds?)\s+(?:(?:really|very|absolutely|simply)\s+)?(?:excellent|great|perfect|amazing|fantastic|flawless|beautiful|brilliant|good)\s*$',text,re.I):
            final='positive';method='explicit_positive_guard'
        else:
            final=prediction['sentiment'];method='electronics_review_tfidf' if mention['aspect']=='general_experience' else 'tfidf_logistic_regression'
    mention.update({'sentiment':final,'sentiment_method':method,'sentiment_cues':cues,
                    'model_prediction':prediction.get('model_prediction'),
                    'model_probabilities':prediction.get('probabilities'),
                    'model_margin':prediction.get('model_margin')})
    mention.pop('feature',None)
    mention.pop('model_input_text',None)


def analyze(records, config=None, *, progress_callback=None):
    """Batch ML inference plus streaming exact issue aggregation.

    records may be a generator. config include_records=False avoids retaining a
    second copy of raw rows. Full source evidence remains available by default.
    A callback receives {stage,processed,total}; total can be null for generators.
    """
    from .sentiment_model import load_model,predict_features,load_review_model,predict_review_texts
    config=dict(config or {})
    requested=config.get('weights',DEFAULT_WEIGHTS)
    if not isinstance(requested,dict): raise ValueError('weights must be a mapping')
    unknown=set(requested)-set(DEFAULT_WEIGHTS)
    if unknown: raise ValueError('Unknown weight(s): '+', '.join(sorted(unknown)))
    weights=dict(DEFAULT_WEIGHTS)
    for key,value in requested.items():
        number=_finite(value)
        if number is None: raise ValueError(f'Weight {key} must be finite and nonnegative')
        weights[key]=number
    if sum(weights.values())<=0: raise ValueError('At least one weight must be positive')
    denom=sum(weights.values());weights={k:v/denom for k,v in weights.items()}
    window_days=int(config.get('trend_window_days',14))
    if not 1<=window_days<=365: raise ValueError('trend_window_days must be between 1 and 365')
    backend=config.get('sentiment_backend','hybrid_tfidf')
    if backend not in ('hybrid_tfidf','rules'): raise ValueError('sentiment_backend must be hybrid_tfidf or rules')
    include_records=bool(config.get('include_records',True))
    chunk_size=int(config.get('batch_size',1024))
    if not 1<=chunk_size<=8192: raise ValueError('batch_size must be between 1 and 8192')
    evidence_limit=config.get('evidence_limit')
    if evidence_limit is not None:
        evidence_limit=int(evidence_limit)
        if evidence_limit<1: raise ValueError('evidence_limit must be positive or omitted')
    model_metadata=load_model()[1] if backend=='hybrid_tfidf' else None
    review_model_metadata=load_review_model()[1] if backend=='hybrid_tfidf' else None
    total_input=len(records) if hasattr(records,'__len__') else None
    if progress_callback: progress_callback({'stage':'model_ready','processed':0,'total':total_input})
    groups={};products={};processed=[];warnings=[];seen_text={};seen_ids={}
    source_counts=Counter();method_counts=Counter()
    counts=Counter();latest=None;oldest=None;chunk=[]

    def flush():
        nonlocal latest,oldest
        if not chunk: return
        all_mentions=[m for row,mentions in chunk for m in mentions]
        if backend=='hybrid_tfidf':
            predictions=[None]*len(all_mentions)
            aspect_indices=[i for i,m in enumerate(all_mentions) if m['aspect']!='general_experience']
            review_indices=[i for i,m in enumerate(all_mentions) if m['aspect']=='general_experience']
            if aspect_indices:
                for i,p in zip(aspect_indices,predict_features([all_mentions[i]['feature'] for i in aspect_indices])): predictions[i]=p
            if review_indices:
                for i,p in zip(review_indices,predict_review_texts([all_mentions[i]['model_input_text'] for i in review_indices])): predictions[i]=p
            counts['model_inference_aspects']+=len(predictions)
            counts['aspect_model_inferences']+=len(aspect_indices)
            counts['review_model_inferences']+=len(review_indices)
        else: predictions=[{} for _ in all_mentions]
        for mention,prediction in zip(all_mentions,predictions):
            _apply_sentiment(mention,prediction,backend)
            method_counts[mention['sentiment_method']]+=1
        for row,mentions in chunk:
            product_id=row['product_id'];dt=row.pop('_parsed_date')
            product=products.setdefault(product_id,{'count':0,'customers':set(),'oldest':None})
            product['count']+=1
            if row['customer_id']: product['customers'].add(row['customer_id'])
            if dt:
                latest=dt if latest is None else max(latest,dt)
                oldest=dt if oldest is None else min(oldest,dt)
                product['oldest']=dt if product['oldest'] is None else min(product['oldest'],dt)
            source_counts[row['source']]+=1
            by_aspect=defaultdict(list)
            for mention in mentions: by_aspect[mention['aspect']].append(mention)
            any_complaint=False
            for aspect,found in by_aspect.items():
                sentiment='negative' if any(m['sentiment']=='negative' for m in found) else ('positive' if any(m['sentiment']=='positive' for m in found) else 'neutral')
                selected=[m for m in found if m['sentiment']==sentiment]
                safety=any(m['safety'] for m in found)
                probabilities=[m['model_probabilities'] for m in selected if m['model_probabilities']]
                probability_mean={c:sum(p[c] for p in probabilities)/len(probabilities) for c in ('negative','neutral','positive')} if probabilities else None
                evidence={'record_id':row['id'],'product_id':product_id,'product_name':row['product_name'],'brand':row['brand'],
                          'text':' / '.join(m['text'] for m in selected),'full_text':row['text'],
                          'source':row['source'],'created_at':row['created_at'],'customer_id':row['customer_id'],
                          'sentiment':sentiment,'safety':safety,'safety_cues':sorted({c for m in found for c in m['safety_cues']}),
                          'sentiment_cues':[m['sentiment_cues'] for m in selected],
                          'sentiment_methods':sorted({m['sentiment_method'] for m in selected}),
                          'model_prediction':selected[0]['model_prediction'],
                          'uncalibrated_class_probabilities':probability_mean,
                          'aspect_terms':sorted({m['term'] for m in found}),
                          'aspect_detection_methods':sorted({m['aspect_detection'] for m in found}),
                          'attachment_count':len(row.get('attachments') or []) if isinstance(row.get('attachments'),list) else 0}
                key=(product_id,aspect)
                group=groups.setdefault(key,{'first':{'product_name':row['product_name'],'brand':row['brand']},'sentiments':Counter(),'customers':set(),
                                             'complaint_dates':Counter(),'completeness_sum':0.0,'severity':ASPECTS.get(aspect,('',.5,''))[1],
                                             'safety':False,'evidence':[],'evidence_count':0,'methods':Counter()})
                group['sentiments'][sentiment]+=1;group['evidence_count']+=1
                group['methods'].update(evidence['sentiment_methods'])
                if sentiment=='negative':
                    any_complaint=True
                    if row['customer_id']: group['customers'].add(row['customer_id'])
                    if dt: group['complaint_dates'][dt]+=1
                    group['completeness_sum']+=(1+bool(dt)+bool(row['customer_id'])+(row['source']!='unspecified')+(product_id!='unassigned'))/5
                    group['severity']=max(group['severity'],_severity(aspect,[evidence]))
                    group['safety']=group['safety'] or safety
                if evidence_limit is None or len(group['evidence'])<evidence_limit:
                    group['evidence'].append(evidence)
                elif safety or sentiment=='negative':
                    # Bounded representative sample, while all aggregate counters
                    # and dates above remain exact. Safety takes precedence.
                    priorities=[(e['safety'],e['sentiment']=='negative') for e in group['evidence']]
                    weakest=min(range(len(priorities)),key=priorities.__getitem__)
                    if (safety,sentiment=='negative')>priorities[weakest]: group['evidence'][weakest]=evidence
                row['analysis']['aspects'].append({'aspect':aspect,'sentiment':sentiment,'safety':safety,
                    'snippets':[m['text'] for m in found],'sentiment_methods':evidence['sentiment_methods'],
                    'uncalibrated_class_probabilities':probability_mean,'aspect_detection_methods':evidence['aspect_detection_methods']})
            counts['complaint_records']+=int(any_complaint)
            counts['general_fallback_records']+=int('general_experience' in by_aspect)
            if include_records: processed.append(row)
        chunk.clear()
        if progress_callback: progress_callback({'stage':'inference','processed':counts['input_records'],'total':total_input})

    for index,raw in enumerate(records):
        counts['input_records']+=1
        if not isinstance(raw,dict) or not isinstance(raw.get('text'),str) or not raw['text'].strip():
            counts['rejected_records']+=1
            if len(warnings)<100: warnings.append(f'Row {index+1}: rejected; text must be a nonempty string.')
            continue
        row=dict(raw);row['id']=str(raw.get('id') or f'row-{index+1}')
        row['text']=raw['text'].strip();row['product_id']=str(raw.get('product_id') or 'unassigned')
        row['product_name']=str(raw.get('product_name') or row['product_id']);row['brand']=str(raw.get('brand') or 'Unspecified brand')
        row['source']=str(raw.get('source') or 'unspecified');row['customer_id']=str(raw.get('customer_id') or '')
        dt=_date(raw.get('created_at'));row['created_at']=dt.isoformat() if dt else None
        if raw.get('created_at') and dt is None:
            counts['invalid_dates']+=1
            if len(warnings)<100: warnings.append(f"Record {row['id']}: invalid date excluded from trend.")
        row['analysis']={'aspects':[],'duplicate_of':None,'date_valid':dt is not None}
        fingerprint=row['product_id']+':'+hashlib.sha256(_normalized(row['text']).encode()).hexdigest()
        duplicate_of=seen_ids.get(row['id']) or seen_text.get(fingerprint)
        counts['accepted_records']+=1
        if duplicate_of:
            row['analysis']['duplicate_of']=duplicate_of;counts['duplicates_removed']+=1
            if include_records:
                flush();processed.append(row)
            continue
        seen_ids[row['id']]=row['id'];seen_text[fingerprint]=row['id'];counts['unique_records']+=1
        row['_parsed_date']=dt
        chunk.append((row,_extract_mentions(row['text'])))
        if len(chunk)>=chunk_size: flush()
    flush()
    if progress_callback: progress_callback({'stage':'ranking','processed':counts['input_records'],'total':total_input})
    ranked=[]
    for (product_id,aspect),group in groups.items():
        count=group['sentiments']['negative']
        if not count: continue
        mentions=sum(group['sentiments'].values());product=products[product_id];total=product['count']
        frequency=count/total;reach=len(group['customers'])/len(product['customers']) if product['customers'] else 0.0
        recent=previous=0
        if latest:
            recent_start=latest-timedelta(days=window_days);previous_start=latest-timedelta(days=2*window_days)
            for dt,n in group['complaint_dates'].items():
                if recent_start<dt<=latest: recent+=n
                elif previous_start<dt<=recent_start: previous+=n
        coverage=bool(latest and product['oldest'] and (latest-product['oldest']).days>=2*window_days-1)
        growth=max(0.0,(recent-previous)/max(1,recent+previous)) if coverage else 0.0
        completeness=group['completeness_sum']/count;safety=group['safety'];severity=group['severity']
        values={'severity':severity,'frequency':frequency,'trend':growth,'negative_sentiment':count/mentions,
                'evidence_completeness':completeness,'customer_reach':reach}
        factors={k:{'value':v,'weight':weights[k],'contribution':100*weights[k]*v} for k,v in values.items()}
        base_score=sum(f['contribution'] for f in factors.values());adjustment=max(0.0,95.0-base_score) if safety else 0.0
        score=base_score+adjustment;tier='critical' if safety or score>=85 else ('high' if score>=65 else ('medium' if score>=40 else 'low'))
        explanation=[f'{count} unique complaint records among {total} unique feedback records for this product ({frequency:.1%}); this is feedback prevalence, not a product failure rate.',
                     f'{count} of {mentions} automatically detected aspect mentions have negative {"ML-assisted" if backend=="hybrid_tfidf" else "rule-based"} sentiment.',
                     f'Evidence metadata completeness is {completeness:.0%}; it is not the probability that the allegation is true.',
                     f'Priority is the sum of six disclosed factor contributions ({base_score:.2f}/100).']
        if safety: explanation.append(f'Physical-safety wording requires human verification; an explicit {adjustment:.2f}-point adjustment raises the score to at least 95.')
        if not coverage: explanation.append('Insufficient product observation span for two complete trend windows; trend contribution is zero.')
        ranked.append({'id':product_id+':'+aspect,'aspect':aspect,'title':ASPECTS.get(aspect,('',1,'Potential safety concern'))[2],
            'product_id':product_id,**group['first'],'priority_score':round(score,6),'base_score':base_score,'safety_adjustment':adjustment,
            'tier':tier,'safety_override':safety,'requires_human_review':True,'complaint_count':count,'mention_count':mentions,
            'product_feedback_count':total,'complaint_rate':frequency,'unique_customers':len(group['customers']),
            'sentiment_counts':dict(group['sentiments']),'sentiment_method_counts':dict(group['methods']),
            'evidence_completeness':completeness,'evidence_completeness_label':'Metadata completeness heuristic; not confidence/probability',
            'factors':factors,'explanation':explanation,
            'trend':{'recent_count':recent,'previous_count':previous,'window_days':window_days,'anchor_date':latest.isoformat() if latest else None,
                     'observation_span_sufficient':coverage,'growth_index':growth,'note':'Raw complaint-count comparison; not exposure-adjusted; missing dates excluded.'},
            'evidence':sorted(group['evidence'],key=lambda e:(not e['safety'],e['sentiment']!='negative',e['record_id'])),
            'evidence_count':group['evidence_count'],'evidence_sampled':len(group['evidence'])<group['evidence_count'],
            'recommended_action':_action(aspect,safety,tier),'baseline_scores':{'frequency':count,'negative_sentiment':count/mentions},
            'revenue_at_risk':None,'revenue_note':'No loss is estimated from review counts or prices.'})
    ranked.sort(key=lambda x:(-x['priority_score'],-x['complaint_count'],x['id']))
    for pos,issue in enumerate(ranked,1): issue['rank']=pos
    for key in ('frequency','negative_sentiment'):
        for pos,issue in enumerate(sorted(ranked,key=lambda x:(-x['baseline_scores'][key],-x['complaint_count'],x['id'])),1):
            issue.setdefault('baseline_ranks',{})[key]=pos
    if counts['duplicates_removed']: warnings.append(f"{counts['duplicates_removed']} duplicate rows excluded from aggregation. Matching normalized text within a product is treated as copied feedback; independently identical wording can be collapsed.")
    if latest is None: warnings.append('No valid dates: trend contribution is zero.')
    summary={k:counts[k] for k in ('input_records','accepted_records','unique_records','duplicates_removed','rejected_records','complaint_records','invalid_dates','general_fallback_records','model_inference_aspects','aspect_model_inferences','review_model_inferences')}
    summary.update({'issue_count':len(ranked),'product_count':len(products),'critical_issues':sum(i['tier']=='critical' for i in ranked),
                    'high_priority_issues':sum(i['tier'] in ('critical','high') for i in ranked),
                    'date_range':{'start':oldest.isoformat() if oldest else None,'end':latest.isoformat() if latest else None},
                    'source_counts':dict(source_counts),'sentiment_decision_counts':dict(method_counts)})
    result={'schema_version':'signaldesk.analysis.v2','summary':summary,'issues':ranked,'records':processed,
            'config':{'weights':weights,'trend_window_days':window_days,'engine_version':VERSION,
                'sentiment_backend':backend,'sentiment_method':'Aspect TF-IDF logistic model + electronics whole-review TF-IDF logistic model, with explicit incident, failure and negation guards' if backend=='hybrid_tfidf' else 'Legacy domain lexicon rules',
                'aspect_method':'Electronics taxonomy spans, clause segmentation, explicit pronoun continuation and general-experience fallback',
                'model_metadata':model_metadata,'review_model_metadata':review_model_metadata,'batch_size':chunk_size,'include_records':include_records,'evidence_limit':evidence_limit,
                'priority_method':'Policy-weighted additive heuristic plus disclosed safety floor'},'warnings':warnings,
            'limitations':['Automatically extracted English electronics aspects and ML polarity can be wrong; human review remains required.',
                'Gold-aspect benchmark scores do not measure this end-to-end extraction pipeline; broader electronics are a domain transfer from laptop training.',
                'Priority scores are policy heuristics, not calibrated probabilities, causal diagnoses, predicted loss or verified defects.',
                'Images/audio/video attachments are metadata only; their content is not analyzed.',
                'No automatic brand delisting, customer messaging, or product restriction is performed.']}
    if progress_callback: progress_callback({'stage':'complete','processed':counts['input_records'],'total':total_input})
    return result
