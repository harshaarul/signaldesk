# SemEval-2014 laptop benchmark

Original train/gold-test XML and lossless sentence-level JSONL conversion. See `provenance.json` for URLs, hashes, counts and access terms.

- Train: 3,045 sentences, 2,358 aspects (987 positive, 866 negative, 460 neutral, 45 conflict).
- Test: 800 sentences, 654 aspects (341 positive, 128 negative, 169 neutral, 16 conflict).
- Original split is unchanged. Do not fit features or choose hyperparameters on test data.
- Data supports aspect extraction/polarity evaluation. It does not provide enterprise priorities, dates, product IDs or sales counts.
- The original task describes fair-use collection under provider terms. A paper's CC-BY license does not automatically license the underlying reviews.

Citation: Pontiki et al. (2014), [SemEval-2014 Task 4](https://aclanthology.org/S14-2004/), DOI 10.3115/v1/S14-2004.
