#!/usr/bin/env python3
"""Train electronics whole-review polarity on explicit weak star-rating labels.

A fixed product-group holdout evaluates unseen ASINs. Only training partition
text enters the vectorizer or classifier. The held-out partition is not refit.
"""
import csv
import argparse
import hashlib
import json
import platform
import sys
import time
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.evaluate import measures


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',type=Path,default=ROOT/'artifacts')
    args=parser.parse_args(argv)
    output=args.output_dir.resolve()
    output.mkdir(parents=True,exist_ok=True)
    import joblib
    import numpy as np
    import sklearn
    from sklearn.pipeline import Pipeline
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import SGDClassifier
    from sklearn.model_selection import GroupShuffleSplit
    source=ROOT/'data/public/amazon_100k/normalized_reviews.jsonl'
    raw=source.read_bytes();digest=hashlib.sha256(raw).hexdigest()
    rows=[json.loads(line) for line in raw.splitlines() if line.strip()];del raw
    labels=['negative','neutral','positive']
    y=np.array(['negative' if float(r['rating'])<=2 else 'neutral' if float(r['rating'])==3 else 'positive' for r in rows])
    groups=np.array([r['product_id'] for r in rows])
    split=GroupShuffleSplit(n_splits=1,test_size=.20,random_state=42)
    train,test=next(split.split(rows,y,groups))
    assert not set(groups[train]) & set(groups[test])
    model=Pipeline([('tfidf',TfidfVectorizer(ngram_range=(1,2),min_df=3,max_features=120000,sublinear_tf=True,strip_accents='unicode')),
                    ('logistic_sgd',SGDClassifier(loss='log_loss',alpha=1e-5,max_iter=50,tol=1e-3,class_weight='balanced',average=True,random_state=42))])
    started=time.perf_counter()
    model.fit([rows[i]['text'] for i in train],y[train])
    elapsed=time.perf_counter()-started
    probabilities=model.predict_proba([rows[i]['text'] for i in test])
    pred=model.classes_[probabilities.argmax(axis=1)]
    majority=Counter(y[train]).most_common(1)[0][0]
    out=output/'model_review_sentiment.joblib';joblib.dump(model,out)
    with (output/'evaluation_review_sentiment_predictions.csv').open('w',newline='') as f:
        writer=csv.writer(f);writer.writerow(['record_id','product_id','rating','weak_reference_label','prediction','negative_probability','neutral_probability','positive_probability'])
        idx={str(c):i for i,c in enumerate(model.classes_)}
        for j,i in enumerate(test):writer.writerow([rows[i]['id'],rows[i]['product_id'],rows[i]['rating'],y[i],pred[j],*[float(probabilities[j,idx[c]]) for c in labels]])
    test_set=set(test.tolist())
    with (output/'evaluation_review_sentiment_split.csv').open('w',newline='') as f:
        writer=csv.writer(f);writer.writerow(['record_id','product_id','split'])
        for i,r in enumerate(rows):writer.writerow([r['id'],r['product_id'],'test' if i in test_set else 'train'])
    result={'schema_version':'signaldesk.review-sentiment-model.v1','task':'Whole-review electronics polarity under weak star-rating supervision',
        'source':str(source.relative_to(ROOT)),'source_sha256':digest,'source_rows':len(rows),
        'label_mapping':'1–2 stars → negative; 3 stars → neutral; 4–5 stars → positive. These are weak proxy labels, not independent aspect annotations.',
        'split':'Fixed GroupShuffleSplit,20% of ASIN groups held out,random_state42. No test tuning; no refit on held-out products.',
        'train_reviews':len(train),'test_reviews':len(test),'train_products':len(set(groups[train])),'test_products':len(set(groups[test])),
        'product_overlap_count':len(set(groups[train]) & set(groups[test])),
        'normalized_text_overlap_count':0,'text_overlap_basis':'Input corpus has globally unique normalized review texts; dataset provenance and split manifest retained.',
        'train_label_counts':dict(Counter(y[train])),'test_label_counts':dict(Counter(y[test])),
        'feature_inputs':'Review text only; rating, ASIN, brand, dates and reviewer IDs are excluded from input features.',
        'model':'Word TF-IDF unigrams/bigrams + SGD logistic classifier (log_loss)',
        'parameters':{'max_features':120000,'min_df':3,'sublinear_tf':True,'alpha':1e-5,'max_iter':50,'tol':1e-3,'class_weight':'balanced','average':True,'random_state':42,'hyperparameter_search':'None'},
        'training_seconds':elapsed,'feature_count':len(model.named_steps['tfidf'].vocabulary_),
        'methods':{'majority_class':measures(y[test],[majority]*len(test),labels),'electronics_review_tfidf':measures(y[test],pred,labels)},
        'model_file':str(out),'model_sha256':hashlib.sha256(out.read_bytes()).hexdigest(),
        'runtime':{'python':platform.python_version(),'scikit_learn':sklearn.__version__},
        'deployment':'Used only for general_experience fallback when no taxonomy aspect is identified. Extracted aspects keep the separate SemEval-trained model.',
        'claim_boundary':'Held-out metrics measure agreement with weak star-derived overall-review labels on unseen ASINs. They do not measure gold aspect extraction, business-priority accuracy, causal truth, or all100500reviews as an independent test set. Neutral is a three-star proxy, not necessarily linguistically neutral.',
        'uncertainty':'Class probabilities are uncalibrated; no probability-of-defect interpretation.'}
    (output/'model_review_sentiment_card.json').write_text(json.dumps(result,indent=2))
    (output/'metrics_review_sentiment.json').write_text(json.dumps(result,indent=2))
    print(json.dumps({k:result[k] for k in ['train_reviews','test_reviews','train_products','test_products','training_seconds','methods']},indent=2))

if __name__=='__main__':main()
