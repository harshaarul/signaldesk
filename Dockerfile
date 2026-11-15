FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends nginx apache2-utils gettext-base && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
COPY engine engine
COPY artifacts/model_sentiment.joblib artifacts/model_sentiment_card.json artifacts/model_review_sentiment.joblib artifacts/model_review_sentiment_card.json artifacts/metrics.json artifacts/metrics_review_sentiment.json artifacts/metrics_v2_real_corpus.json artifacts/real_corpus_benchmark.json artifacts/
COPY data/public/amazon_100k/normalized_reviews.jsonl.gz data/public/amazon_100k/provenance.json data/public/amazon_100k/
COPY deployment deployment
RUN python deployment/unpack_corpus.py && python deployment/unpack_snapshot.py
ENV PYTHONUNBUFFERED=1 SIGNALDESK_DB=/var/lib/signaldesk/signaldesk.sqlite3
EXPOSE 10000
CMD ["bash", "deployment/start.sh"]
