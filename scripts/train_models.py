"""Reproduce model training in a new candidate directory and compare saved metrics."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def preflight(model):
    if not (3,9) <= sys.version_info[:2] <= (3,12):
        raise ValueError('Use Python 3.9–3.12 and Setup_Project.command.')
    import joblib, numpy, scipy, sklearn
    needed=[]
    if model in ('both','review'):
        needed+=['data/public/amazon_100k/normalized_reviews.jsonl']
    if model in ('both','aspect'):
        needed+=['data/public/semeval2014/train.jsonl','data/public/semeval2014/test.jsonl',
                 'data/public/semeval2014_restaurants/test.jsonl']
    needed+=['artifacts/model_sentiment.joblib','artifacts/model_review_sentiment.joblib',
             'artifacts/model_sentiment_card.json','artifacts/model_review_sentiment_card.json']
    missing=[name for name in needed if not (ROOT/name).is_file()]
    if missing:
        raise ValueError('Missing files: '+', '.join(missing)+'. Extract the complete distribution ZIP first.')
    versions={'numpy':numpy.__version__,'scipy':scipy.__version__,'scikit-learn':sklearn.__version__,
              'joblib':joblib.__version__}
    pins={'numpy':'2.0.2','scipy':'1.13.1','scikit-learn':'1.6.1','joblib':'1.5.3'}
    if versions!=pins:
        raise ValueError('Runtime differs from pinned model versions. Run Setup_Project.command. Found '+str(versions))
    return {name:digest(ROOT/name) for name in needed},versions


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model',choices=['both','aspect','review'],default='both')
    p.add_argument('--check',action='store_true',help='Check dependencies and input files without training.')
    p.add_argument('--output-dir',type=Path,help='New candidate folder; must not already exist.')
    args=p.parse_args(argv)
    inputs,versions=preflight(args.model)
    if args.check:
        print(json.dumps({'status':'ready','model':args.model,'versions':versions,'inputs':inputs},indent=2));return
    output=(args.output_dir or ROOT/'artifacts/training_runs'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')).resolve()
    output.mkdir(parents=True,exist_ok=False)
    models={name:inputs[name] for name in inputs if name.endswith('.joblib')}
    baseline_aspect=json.loads((ROOT/'artifacts/model_sentiment_card.json').read_text())
    baseline_review=json.loads((ROOT/'artifacts/model_review_sentiment_card.json').read_text())
    report={'status':'running','model':args.model,'inputs_sha256':inputs,'versions':versions,
            'active_models_before':models,'results':{},'automatic_activation':False,
            'interpretation':'Same-data retraining reproduces the experiment; it does not guarantee improved generalization. Deltas compare recorded baseline metrics. Input hashes identify this run; changing test data invalidates a direct comparison.'}
    receipt=output/'training_report.json'
    receipt.write_text(json.dumps(report,indent=2))
    try:
        if args.model in ('both','aspect'):
            from scripts.evaluate import sentiment_benchmark
            print('Training aspect model and evaluating held-out aspect terms...',flush=True)
            candidate=sentiment_benchmark(output)
            base=baseline_aspect['methods']['tfidf_logistic_regression']
            result=candidate['methods']['tfidf_logistic_regression']
            report['results']['aspect']={'baseline':base,'candidate':result,
                'accuracy_delta':result['accuracy']-base['accuracy'],'macro_f1_delta':result['macro_f1']-base['macro_f1']}
        if args.model in ('both','review'):
            from scripts.train_review_sentiment import main as train_review
            print('Training review model with a fixed product-disjoint holdout...',flush=True)
            train_review(['--output-dir',str(output)])
            candidate=json.loads((output/'model_review_sentiment_card.json').read_text())
            base=baseline_review['methods']['electronics_review_tfidf']
            result=candidate['methods']['electronics_review_tfidf']
            report['results']['review']={'baseline':base,'candidate':result,
                'same_source_as_baseline':candidate['source_sha256']==baseline_review['source_sha256'],
                'accuracy_delta':result['accuracy']-base['accuracy'],'macro_f1_delta':result['macro_f1']-base['macro_f1'],
                'train_reviews':candidate['train_reviews'],'test_reviews':candidate['test_reviews']}
        for name,sha in models.items():
            if digest(ROOT/name)!=sha:
                raise RuntimeError('Active model changed during training: '+name)
        report['status']='complete'
        report['active_models_unchanged']=True
    except Exception as exc:
        report['status']='failed';report['error']=str(exc);raise
    finally:
        receipt.write_text(json.dumps(report,indent=2))
    print('Candidate models and comparison saved to '+str(output),flush=True)
    print('The application still uses the original models. Read training_report.json before considering activation.')


if __name__=='__main__':main()
