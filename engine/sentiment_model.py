"""Cached batch inference for the locally trained, held-out-evaluated TF-IDF model.

Deployment obtains aspect spans from the electronics taxonomy, never gold labels.
Probabilities are classifier outputs, not calibrated evidence truth or business risk.
"""
from functools import lru_cache
from pathlib import Path
import argparse
import hashlib
import json
import re

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL_PATH = ROOT / 'artifacts/model_sentiment.joblib'


def aspect_feature(text, aspect, start=None, stop=None):
    """Match the benchmark's target + eight-token local context representation."""
    if start is None:
        start = text.casefold().find(aspect.casefold())
    if start < 0:
        # A clearly labelled general-experience fallback, not an invented span.
        local = ' '.join(text.split()[:240])
    else:
        stop = start + len(aspect) if stop is None else stop
        before = re.findall(r'\S+', text[:start])[-8:]
        after = re.findall(r'\S+', text[stop:])[:8]
        local = ' '.join(before + [text[start:stop]] + after)
    return 'target ' + aspect + ' context ' + local, local


@lru_cache(maxsize=3)
def _load_cached(path, modified_ns, size):
    try:
        import joblib
    except ImportError as exc:
        raise RuntimeError('ML sentiment requires the evaluation environment. Run scripts/run_evaluation.sh --setup, then start the app with that Python interpreter.') from exc
    model = joblib.load(path)
    if set(model.classes_) != {'negative', 'neutral', 'positive'}:
        raise RuntimeError('The sentiment artifact must provide negative, neutral and positive classes.')
    card_path = Path(path).with_name('model_sentiment_card.json')
    card = json.loads(card_path.read_text()) if card_path.exists() else {}
    digest = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    metadata = {'name':'TF-IDF + logistic regression', 'artifact':str(Path(path).relative_to(ROOT)) if Path(path).is_relative_to(ROOT) else str(path),
                'sha256':digest, 'training_source':'SemEval 2014 laptop training split; one exact train/test overlap removed',
                'training_examples':card.get('train_aspects_used'), 'classes':[str(c) for c in model.classes_],
                'feature_schema':'target-term + 8-token left/right context; word unigrams/bigrams',
                'deployment_spans':'Automatically detected electronics taxonomy spans; no gold labels required',
                'heldout_gold_aspect_macro_f1':card.get('methods',{}).get('tfidf_logistic_regression',{}).get('macro_f1'),
                'evaluation_boundary':'Gold-aspect benchmark accuracy is not end-to-end deployed extraction accuracy. Electronics outside the laptop domain represent domain shift.',
                'probability_status':'Uncalibrated class probabilities; not allegation truth or business loss.'}
    return model, metadata


def load_model(model_path=None):
    path = Path(model_path or DEFAULT_MODEL_PATH).resolve()
    if not path.is_file():
        raise RuntimeError('Trained sentiment model missing: run scripts/evaluate.py in the evaluation environment to create artifacts/model_sentiment.joblib.')
    stat = path.stat()
    return _load_cached(str(path), stat.st_mtime_ns, stat.st_size)


def predict_features(features, model_path=None, batch_size=2048):
    """One cached model; sparse batch vectorization, no per-record model loads."""
    model, metadata = load_model(model_path)
    results = []
    for offset in range(0, len(features), batch_size):
        probabilities = model.predict_proba(features[offset:offset+batch_size])
        for values in probabilities:
            index = int(values.argmax())
            order = sorted((float(v) for v in values),reverse=True)
            results.append({'sentiment':str(model.classes_[index]),
                'probabilities':{str(label):float(v) for label,v in zip(model.classes_,values)},
                'model_margin':order[0]-order[1], 'model_prediction':str(model.classes_[index])})
    return results


def predict_aspect(text, aspect, model_path=None):
    if not text or not aspect:
        raise ValueError('text and aspect must be nonempty strings')
    if aspect.casefold() not in text.casefold():
        raise ValueError('The aspect term must occur in the supplied text')
    feature, local = aspect_feature(text,aspect)
    prediction = predict_features([feature],model_path)[0]
    return {'aspect':aspect,'polarity':prediction['sentiment'],'local_context':local,
            'uncalibrated_class_probabilities':prediction['probabilities'],'model_metadata':load_model(model_path)[1]}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--text',required=True);parser.add_argument('--aspect',required=True)
    args=parser.parse_args()
    print(json.dumps(predict_aspect(args.text,args.aspect),indent=2))

if __name__=='__main__':main()


@lru_cache(maxsize=2)
def _load_review_cached(path, modified_ns, size):
    import joblib
    model=joblib.load(path)
    card=json.loads(Path(path).with_name('model_review_sentiment_card.json').read_text())
    if set(model.classes_)!={'negative','neutral','positive'}:
        raise RuntimeError('The electronics review model must provide all three polarity classes.')
    metadata={'name':card['model'],'artifact':str(Path(path).relative_to(ROOT)),
        'sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest(),
        'training_source':'Amazon Reviews 2018 Electronics; fixed ASIN-group training partition',
        'training_examples':card['train_reviews'],'test_examples':card['test_reviews'],
        'training_products':card['train_products'],'test_products':card['test_products'],
        'label_mapping':card['label_mapping'],'source_sha256':card['source_sha256'],
        'heldout_weak_label_macro_f1':card['methods']['electronics_review_tfidf']['macro_f1'],
        'heldout_weak_label_accuracy':card['methods']['electronics_review_tfidf']['accuracy'],
        'deployment_scope':'General-experience whole-review fallback only; no replacement of aspect polarity model.',
        'evaluation_boundary':card['claim_boundary'],'probability_status':'Uncalibrated class probabilities; not defect probability.'}
    return model,metadata


def load_review_model():
    path=ROOT/'artifacts/model_review_sentiment.joblib'
    if not path.exists():
        raise RuntimeError('Electronics review sentiment model missing. Run scripts/train_review_sentiment.py in the evaluation environment.')
    stat=path.stat();return _load_review_cached(str(path),stat.st_mtime_ns,stat.st_size)


def predict_review_texts(texts,batch_size=1024):
    model,_=load_review_model();results=[]
    for offset in range(0,len(texts),batch_size):
        probabilities=model.predict_proba(texts[offset:offset+batch_size])
        for values in probabilities:
            order=sorted((float(v) for v in values),reverse=True)
            label=str(model.classes_[int(values.argmax())])
            results.append({'sentiment':label,'model_prediction':label,'model_margin':order[0]-order[1],
                            'probabilities':{str(c):float(v) for c,v in zip(model.classes_,values)}})
    return results
