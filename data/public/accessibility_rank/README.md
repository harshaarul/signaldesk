# Accessibility Rank: original author priority dataset

307 human-coded app accessibility reviews, released with the author paper and downloaded from [Zenodo record14890324](https://zenodo.org/records/14890324), DOI10.5281/zenodo.14890324. The record states **CC BY4.0**.

Use `annotated_reviews.csv`: columns `review`, `rating`, `m_label`. Label distribution: High30, Medium81, Low196. Original RAR archive retained; its MD5 matches the repository checksum. No source code from the archive was executed. See `provenance.json` for hashes and exact member paths.

`coder_labels.csv` contains intermediate coder annotations and is not the final consensus corpus. `source_reviews.csv` is the broader original collection containing some NUL characters; its inclusion does not imply it has final priority labels.

No official train/test split is given in the307-row final CSV. Use a clearly declared fixed stratified split or cross-validation. Keep normalized duplicate texts together. Do not call a new baseline a replication of the paper unless its full protocol is reproduced.

The priorities concern usability/accessibility in apps. They supply independent priority labels for an external-domain experiment, not evidence that laptop business-priority weights or safety scores are correct. The30 High examples mean class-specific estimates have substantial sampling uncertainty.

Citation: Xiaoqi Chai, James Tizard, Kelly Blincoe (2025). *Accessibility rank: a machine learning approach for prioritizing accessibility user feedback*. Empirical Software Engineering30,145. [DOI10.1007/s10664-025-10677-3](https://doi.org/10.1007/s10664-025-10677-3).
