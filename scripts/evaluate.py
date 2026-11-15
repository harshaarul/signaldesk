#!/usr/bin/env python3
"""Reproducible held-out sentiment, external priority and system checks.

Never treats the deterministic demo's authored scenarios as priority gold labels.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import os
import platform
import re
import resource
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine.pipeline import analyze, _sentiment, DEFAULT_WEIGHTS


def normalized(text):
    return re.sub(r'\W+', ' ', text.casefold()).strip()


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def examples(sentences):
    out = []
    for row in sentences:
        for aspect in row['aspects']:
            if aspect['polarity'] == 'conflict':
                continue
            start, stop = int(aspect['from']), int(aspect['to'])
            before = re.findall(r"\S+", row['text'][:start])[-8:]
            after = re.findall(r"\S+", row['text'][stop:])[:8]
            local = ' '.join(before + [row['text'][start:stop]] + after)
            # Gold spans are supplied by this benchmark, not extracted by model.
            feature = 'target ' + aspect['term'] + ' context ' + local
            out.append({'sentence_id': row['sentence_id'], 'text':row['text'], 'term':aspect['term'], 'local':local, 'feature':feature, 'label':aspect['polarity']})
    return out


def model_pipeline():
    from sklearn.pipeline import Pipeline
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    return Pipeline([('tfidf', TfidfVectorizer(ngram_range=(1,2), min_df=1, max_features=50000, sublinear_tf=True, strip_accents='unicode')),
                     ('logistic', LogisticRegression(C=2.0, max_iter=1500, class_weight='balanced', random_state=42))])


def measures(y, pred, labels):
    from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix
    precision, recall, f1, _ = precision_recall_fscore_support(y, pred, labels=labels, average='macro', zero_division=0)
    per = precision_recall_fscore_support(y, pred, labels=labels, zero_division=0)
    return {'accuracy': float(accuracy_score(y,pred)), 'macro_precision':float(precision), 'macro_recall':float(recall), 'macro_f1':float(f1),
            'labels': labels, 'confusion_matrix':confusion_matrix(y,pred,labels=labels).tolist(),
            'per_class':{label:{'precision':float(per[0][i]),'recall':float(per[1][i]),'f1':float(per[2][i]),'support':int(per[3][i])} for i,label in enumerate(labels)}}


def bootstrap_sentence_ci(rows, pred, labels):
    import numpy as np
    from sklearn.metrics import f1_score
    grouped = defaultdict(list)
    for i,r in enumerate(rows): grouped[r['sentence_id']].append(i)
    groups = list(grouped.values())
    rng = np.random.default_rng(42)
    values = []
    y = [r['label'] for r in rows]
    for _ in range(400):
        indices = [i for g in rng.integers(0,len(groups),size=len(groups)) for i in groups[g]]
        values.append(f1_score([y[i] for i in indices], [pred[i] for i in indices],labels=labels,average='macro',zero_division=0))
    low, high = np.percentile(values,[2.5,97.5])
    return {'macro_f1_percentile_95': [float(low),float(high)], 'resamples':400,'resampling_unit':'sentence (all aspect terms kept together)','seed':42}


def sentiment_benchmark(output_dir=None):
    import joblib
    import sklearn
    output_dir=Path(output_dir) if output_dir is not None else ROOT/'artifacts'
    output_dir.mkdir(parents=True,exist_ok=True)
    folder = ROOT / 'data/public/semeval2014'
    train_sentences = read_jsonl(folder/'train.jsonl')
    test_sentences = read_jsonl(folder/'test.jsonl')
    test_texts = {normalized(r['text']) for r in test_sentences}
    overlap = [r for r in train_sentences if normalized(r['text']) in test_texts]
    train_clean = [r for r in train_sentences if normalized(r['text']) not in test_texts]
    train, test = examples(train_clean), examples(test_sentences)
    model = model_pipeline()
    model.fit([r['feature'] for r in train],[r['label'] for r in train])
    labels = ['negative','neutral','positive']
    predicted = model.predict([r['feature'] for r in test]).tolist()
    majority = Counter(r['label'] for r in train).most_common(1)[0][0]
    rule_pred = [_sentiment(r['local'])[0] for r in test]
    methods = {'majority_class':measures([r['label'] for r in test],[majority]*len(test),labels),
               'domain_lexicon_rules':measures([r['label'] for r in test],rule_pred,labels),
               'tfidf_logistic_regression':measures([r['label'] for r in test],predicted,labels)}
    methods['tfidf_logistic_regression']['bootstrap'] = bootstrap_sentence_ci(test,predicted,labels)
    out_path = output_dir / 'model_sentiment.joblib'
    joblib.dump(model,out_path)
    errors = []
    for r,pred,rule in zip(test,predicted,rule_pred):
        errors.append({'sentence_id':r['sentence_id'],'text':r['text'],'aspect':r['term'],'gold':r['label'],'tfidf_prediction':pred,'rules_prediction':rule})
    with (output_dir/'evaluation_sentiment_predictions.csv').open('w',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=list(errors[0])); writer.writeheader();writer.writerows(errors)
    # Predeclared transfer: laptop train -> restaurant test, no restaurant training.
    restaurants = examples(read_jsonl(ROOT/'data/public/semeval2014_restaurants/test.jsonl'))
    rest_pred = model.predict([r['feature'] for r in restaurants]).tolist()
    cross = measures([r['label'] for r in restaurants], rest_pred, labels)
    cross['n_aspects'] = len(restaurants)
    cross['majority_class_baseline'] = measures([r['label'] for r in restaurants],[majority]*len(restaurants),labels)
    cross['claim_boundary'] = 'Aspect-polarity transfer only. Does not demonstrate business-priority transfer; no restaurant training or adaptation.'
    metadata = {'task':'Gold aspect-term polarity classification','training_sentences_official':len(train_sentences),'test_sentences_official':len(test_sentences),
                'train_aspects_used':len(train),'test_aspects_used':len(test),'training_label_counts':dict(Counter(r['label'] for r in train)),
                'test_label_counts':dict(Counter(r['label'] for r in test)),
                'conflict_handling':'Conflict-labelled terms excluded from both train and test; three-class experiment, not directly comparable to official four-class score.',
                'train_conflict_excluded':sum(a['polarity']=='conflict' for r in train_sentences for a in r['aspects']),
                'test_conflict_excluded':sum(a['polarity']=='conflict' for r in test_sentences for a in r['aspects']),
                'split_leakage_check':{'normalized_exact_sentence_overlaps':len(overlap),'removed_from_training':len(overlap),'overlap_sentence_ids':[r['sentence_id'] for r in overlap],'test_sentences_removed':0},
                'feature_extraction':'Gold target term plus eight tokens before/after its annotated span; word TF-IDF unigrams and bigrams.',
                'parameters':{'C':2.0,'class_weight':'balanced','max_iter':1500,'max_features':50000,'random_state':42,'hyperparameter_search':'None; fixed predeclared configuration'},
                'deployment':'Version2 deploys this classifier on automatically extracted aspect contexts. Its gold-aspect benchmark is conditional polarity evaluation, not end-to-end deployment accuracy. A separate weak-star-label electronics model handles general-review fallback.',
                'methods':methods,'cross_domain_restaurants':cross,
                'model_file':'artifacts/model_sentiment.joblib','model_sha256':hashlib.sha256(out_path.read_bytes()).hexdigest(),'scikit_learn_version':sklearn.__version__}
    (output_dir/'model_sentiment_card.json').write_text(json.dumps(metadata,indent=2))
    return metadata


def external_priority_benchmark():
    import numpy as np
    from sklearn.model_selection import StratifiedKFold
    from sklearn.metrics import ndcg_score
    from scipy.stats import spearmanr
    all_rows = list(csv.DictReader((ROOT/'data/public/accessibility_rank/annotated_reviews.csv').open()))
    dedup = {}
    for row in all_rows:
        key = normalized(row['review'])
        if key in dedup and dedup[key]['m_label'] != row['m_label']:
            raise ValueError('Contradictory duplicated priority labels')
        dedup[key] = row
    rows = list(dedup.values())
    texts = [r['review'] for r in rows]
    labels = ['Low','Medium','High']
    y = np.array([r['m_label'] for r in rows])
    relevance = {'Low':0,'Medium':1,'High':2}
    splitter = StratifiedKFold(n_splits=5,shuffle=True,random_state=42)
    all_pred = ['']*len(rows)
    all_majority = ['']*len(rows)
    all_rating_pred = ['']*len(rows)
    fold_metrics, predictions = [], []
    for fold,(train_idx,test_idx) in enumerate(splitter.split(texts,y),1):
        model = model_pipeline()
        model.fit([texts[i] for i in train_idx],y[train_idx])
        pred = model.predict([texts[i] for i in test_idx]).tolist()
        probability = model.predict_proba([texts[i] for i in test_idx])
        ordinal = probability @ np.array([relevance[c] for c in model.classes_])
        truth = np.array([relevance[y[i]] for i in test_idx])
        rating_scores = np.array([5 - float(rows[i]['rating']) for i in test_idx])
        majority = Counter(y[train_idx]).most_common(1)[0][0]
        for j,i in enumerate(test_idx):
            all_pred[i] = pred[j]; all_majority[i] = majority
            r = float(rows[i]['rating'])
            all_rating_pred[i] = 'High' if r<=2 else ('Medium' if r==3 else 'Low')
            predictions.append({'fold':fold,'row_index':int(i),'gold':str(y[i]),'prediction':pred[j],'expected_ordinal_score':float(ordinal[j]),'rating':r})
        f = measures(y[test_idx],pred,labels)
        f.update({'fold':fold,'train_n':len(train_idx),'test_n':len(test_idx),
                  'ndcg_at_10':float(ndcg_score([truth],[ordinal],k=10)),
                  'rating_ndcg_at_10':float(ndcg_score([truth],[rating_scores],k=10)),
                  'tied_majority_ndcg_at_10':float(ndcg_score([truth],[np.ones(len(test_idx))],k=10)),
                  'spearman_ordinal':float(spearmanr(truth,ordinal).statistic)})
        fold_metrics.append(f)
    def stats(field):
        a = [f[field] for f in fold_metrics]
        return {'mean':float(np.mean(a)),'sample_std':float(np.std(a,ddof=1))}
    result = {'dataset':'Accessibility Rank final consensus annotated app reviews','source':'https://zenodo.org/records/14890324',
              'license':'CC BY 4.0 per author deposit','original_rows':len(all_rows),'unique_normalized_texts':len(rows),
              'duplicate_rows_removed':len(all_rows)-len(rows),'class_counts':dict(Counter(y)),
              'protocol':'Our deterministic stratified 5-fold cross-validation (seed42), after deduplicating normalized texts. Vectorizer and classifier fit inside each fold; no author split claimed.',
              'target':'Author consensus Low/Medium/High accessibility-priority labels. Text-only classifier; ratings used solely for separately labelled simple baseline.',
              'methods':{'majority_class':measures(y,all_majority,labels),
                         'rating_rule_baseline':measures(y,all_rating_pred,labels),
                         'tfidf_logistic_regression':measures(y,all_pred,labels)},
              'ranking':{'relevance':'Low=0, Medium=1, High=2; linear gains with sklearn ndcg_score; predicted expected ordinal class score',
                         'pool':'Each held-out fold is a separate review-ranking pool; NDCG@10 averaged across five folds.',
                         'tfidf_ndcg_at_10':stats('ndcg_at_10'),'rating_ndcg_at_10':stats('rating_ndcg_at_10'),
                         'tied_majority_ndcg_at_10':stats('tied_majority_ndcg_at_10'),'spearman_ordinal':stats('spearman_ordinal')},
              'folds':fold_metrics,
              'claim_boundary':'Separate external priority classification/ranking benchmark. Not the deployed laptop policy score, not a validated enterprise priority model, and not evidence of laptop business-priority transfer.'}
    (ROOT/'artifacts/evaluation_priority_predictions.json').write_text(json.dumps(predictions,indent=2))
    return result


def policy_checks():
    from scipy.stats import spearmanr
    records = json.loads((ROOT/'data/demo/enterprise_feedback.json').read_text())
    base = analyze(records)
    ids = [i['id'] for i in base['issues']]
    base_ranks = {i['id']:i['rank'] for i in base['issues']}
    sensitivity = []
    for key in DEFAULT_WEIGHTS:
        for multiple in [.8,1.2]:
            weights = dict(DEFAULT_WEIGHTS); weights[key] *= multiple
            variant = analyze(records,{'weights':weights})
            ranks = {i['id']:i['rank'] for i in variant['issues']}
            sensitivity.append({'changed_weight':key,'multiplier':multiple,
                                'spearman_to_default':float(spearmanr([base_ranks[i] for i in ids],[ranks[i] for i in ids]).statistic),
                                'top3_overlap':len(set(ids[:3]) & {i['id'] for i in variant['issues'][:3]}) / min(3,len(ids)),
                                'top_issue':variant['issues'][0]['id']})
    comparison = [{k:i[k] for k in ['id','title','priority_score','tier','complaint_count','mention_count','rank','baseline_ranks','safety_override']} for i in base['issues']]
    return {'data':'180 fictional deterministic demo rows; 172 after deduplication',
            'not_ground_truth':'Scenario behavior and robustness checks only. No priority accuracy, MAP or NDCG asserted for this synthetic demonstration.',
            'summary':base['summary'],'baseline_rank_comparison':comparison,
            'sensitivity':sensitivity,
            'sensitivity_summary':{'variants':len(sensitivity),'minimum_spearman':min(s['spearman_to_default'] for s in sensitivity),
                                   'mean_top3_overlap':sum(s['top3_overlap'] for s in sensitivity)/len(sensitivity),
                                   'safety_top1_all_variants':all(s['top_issue']==ids[0] for s in sensitivity)},
            'interpretation':'Agreement under these local perturbations does not prove optimal weights. Frequency and sentiment rankings have no independently validated correctness on this demo.'}


def performance_worker(size):
    originals = json.loads((ROOT/'data/demo/enterprise_feedback.json').read_text())[:172]
    rows=[]
    for i in range(size):
        source = originals[i % len(originals)]
        row = dict(source);row['id']=f'load-{i}';row['customer_id']=f'load-customer-{i}'
        row['text'] = source['text'] + f' Submission reference {i}.'
        rows.append(row)
    started = time.perf_counter()
    result = analyze(rows)
    elapsed = time.perf_counter()-started
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    rss_mb = rss / (1024*1024) if platform.system()=='Darwin' else rss / 1024
    print(json.dumps({'records':size,'unique_records':result['summary']['unique_records'],'issues':len(result['issues']),
                      'elapsed_seconds':elapsed,'records_per_second':size/elapsed,'peak_process_rss_mib':rss_mb,
                      'scope':'One local Python process; data generated in memory; analysis timed only. Peak RSS includes interpreter, input and result. Synthetic throughput, not production capacity.'}))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--performance-worker',type=int);parser.add_argument('--skip-performance',action='store_true');args=parser.parse_args()
    if args.performance_worker:
        performance_worker(args.performance_worker);return
    (ROOT/'artifacts').mkdir(exist_ok=True)
    results={'generated_at_utc':__import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat(),
             'random_seed':42,'runtime':{'python':platform.python_version(),'system':platform.system(),'machine':platform.machine()},
             'sentiment':sentiment_benchmark(),'external_priority':external_priority_benchmark(),'policy_checks':policy_checks()}
    results['performance']=[]
    if not args.skip_performance:
        for size in [10000,50000]:
            command=[sys.executable,str(Path(__file__).resolve()),'--performance-worker',str(size)]
            worker=subprocess.run(command,capture_output=True,text=True,check=True,timeout=180)
            results['performance'].append(json.loads(worker.stdout))
    test_run=subprocess.run([sys.executable,'-m','pytest','-q','tests/test_engine.py'],cwd=ROOT,capture_output=True,text=True)
    results['engine_tests']={'returncode':test_run.returncode,'output':test_run.stdout.strip()}
    if test_run.returncode: raise RuntimeError(test_run.stdout+test_run.stderr)
    (ROOT/'artifacts/metrics.json').write_text(json.dumps(results,indent=2))
    summary={'sentiment':{name:{k:value[k] for k in ['accuracy','macro_f1']} for name,value in results['sentiment']['methods'].items()},
             'restaurant_transfer':{k:results['sentiment']['cross_domain_restaurants'][k] for k in ['accuracy','macro_f1','n_aspects']},
             'external_priority':{name:{k:value[k] for k in ['accuracy','macro_f1']} for name,value in results['external_priority']['methods'].items()},
             'external_priority_ranking':results['external_priority']['ranking'],
             'policy_sensitivity':results['policy_checks']['sensitivity_summary'],'performance':results['performance'],'engine_tests':results['engine_tests']}
    (ROOT/'artifacts/evaluation_summary.json').write_text(json.dumps(summary,indent=2))
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
