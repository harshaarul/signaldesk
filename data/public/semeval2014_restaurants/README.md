# SemEval-2014 restaurant benchmark

Original training/gold-test XML and sentence-level JSONL. Same conversion and terms as sibling laptop corpus. Provenance and SHA-256 recorded in provenance.json.

- Train: 3,041 sentences, 3,693 aspects (2,164 positive, 805 negative, 633 neutral, 91 conflict).
- Test: 800 sentences, 1,134 aspects (728 positive, 196 negative, 196 neutral, 14 conflict).
- An unchanged laptop model tested here measures aspect-polarity domain transfer, not business priority transfer.
- Do not train on restaurant data and describe the result as zero-shot laptop-to-restaurant transfer.

Citation: [Pontiki et al. 2014](https://aclanthology.org/S14-2004/).
