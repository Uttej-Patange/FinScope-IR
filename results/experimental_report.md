# Experimental report

Documents: 81

Index configuration: {'lowercase': True, 'stopwords': True, 'hyphen': 'split', 'normalization': 'lemma', 'min_length': 2}
Index built: 2026-12-12 13:34:20

## Q1/Q2 Preprocessing

Run: 2026-12-12 13:35:16
Parameters: {"configs": ["Tokenization only", "+ Lowercasing", "+ Stopword removal", "+ Hyphen split", "+ Stemming", "+ Lemmatization"], "queries": 15, "k": 10, "model": "TF-IDF ranked over the union of postings", "labels": "Labels drafted by the assistant and verified by the student. A document is relevant when it discusses the query topic substantively: the topic (including variants and synonyms) is mentioned many times, or the whole document is about the topic judged from its title. Passing mentions are not relevant."}

Configuration | Vocabulary size | Tokens indexed | Processing time (s) | P@10 | R@10 | F1@10 | MAP | Queries evaluated
--- | --- | --- | --- | --- | --- | --- | --- | ---
Tokenization only | 145303 | 4213322 | 6.04 | 0.7643 | 0.6005 | 0.6444 | 0.7771 | 14
+ Lowercasing | 133195 | 4213322 | 6.21 | 0.7929 | 0.5967 | 0.6602 | 0.8355 | 14
+ Stopword removal | 133035 | 2831764 | 6.54 | 0.7929 | 0.5967 | 0.6602 | 0.8385 | 14
+ Hyphen split | 125253 | 2908769 | 7.61 | 0.7857 | 0.5919 | 0.6545 | 0.8319 | 14
+ Stemming | 116392 | 2908769 | 8.9 | 0.8 | 0.6145 | 0.6704 | 0.8256 | 14
+ Lemmatization | 122492 | 2908769 | 7.16 | 0.7786 | 0.5868 | 0.6486 | 0.818 | 14

Interpretation: MAP moved from 0.777 (tokenization only) to 0.838 for '+ Stopword removal'. Stages that raised MAP: lowercasing, stop-word removal; stages that lowered it: hyphen splitting. Stemming reduced the vocabulary to 116,392 terms (MAP 0.826, 8.9 s); lemmatization kept 122,492 terms (MAP 0.818, 7.16 s).

Inference: Stemming gave the better retrieval quality on this dataset (MAP 0.826 vs 0.818, F1@10 0.670 vs 0.649). The choice is based on measured retrieval effectiveness, not on vocabulary reduction alone.

Limitations: 14 labelled queries on one corpus; labels were drafted by the assistant and verified by the student, so they are partly subjective. Small MAP differences may not be significant. The lemmatizer uses the noun part of speech only.

## Q3 Phrase retrieval

Run: 2026-12-12 13:40:38
Parameters: {"phrases": ["reserve bank of india", "non performing assets", "gross non performing assets", "capital adequacy ratio", "repo rate", "credit to deposit ratio", "know your customer", "financial literacy", "anti money laundering", "priority sector lending", "net interest margin", "banking sector"], "repetitions": 20, "timer": "perf_counter_ns", "aggregation": "median", "documents": 81}

Phrase | Processed terms | Length | Biword candidates | Positional verified | False positives | Biword median (ms) | Positional median (ms)
--- | --- | --- | --- | --- | --- | --- | ---
reserve bank of india | reserve bank india | 3 | 35 | 35 | 0 | 0.0037 | 4.211
non performing assets | non performing asset | 3 | 16 | 16 | 0 | 0.002818 | 1.439
gross non performing assets | gross non performing asset | 4 | 15 | 15 | 0 | 0.003573 | 1.461
capital adequacy ratio | capital adequacy ratio | 3 | 16 | 16 | 0 | 0.002992 | 0.549
repo rate | repo rate | 2 | 18 | 18 | 0 | 0.002299 | 0.3731
credit to deposit ratio | credit deposit ratio | 3 | 11 | 9 | 2 | 0.00258 | 1.368
know your customer | know customer | 2 | 15 | 15 | 0 | 0.001943 | 0.4424
financial literacy | financial literacy | 2 | 23 | 23 | 0 | 0.002347 | 0.9618
anti money laundering | anti money laundering | 3 | 19 | 19 | 0 | 0.0032 | 0.0758
priority sector lending | priority sector lending | 3 | 16 | 16 | 0 | 0.002818 | 0.4614
net interest margin | net interest margin | 3 | 17 | 17 | 0 | 0.002958 | 0.9707
banking sector | banking sector | 2 | 18 | 18 | 0 | 0.00226 | 0.7229

Interpretation: Across 12 phrases the biword index returned 219 candidate documents, of which 2 (0.9%) did not contain the phrase. False positives for 2-term phrases: 0; for 3+ term phrases: 2. Median query time: biword 0.0028 ms, positional 0.8424 ms.

Inference: The positional index was more accurate: it verifies that the terms occur at consecutive positions, so it returned no false positives. The biword index is exact for two-term phrases but, for longer phrases, intersecting document-level pair postings admits documents where the pairs occur at different places.

Limitations: The biword index was faster on this workload. Results depend on the stop-word setting (removing stop words changes positions and merges 'bank of india' with 'bank india') and on the phrase set.

## Q4 Dictionary performance

Run: 2026-12-12 13:40:55
Parameters: {"t": 3, "order": "random", "terms": 122492, "bst_height": 42, "btree_height": 9, "bst_build_ms": 653.098365, "btree_build_ms": 753.555306, "repetitions": 50, "timer": "perf_counter_ns", "aggregation": "median", "queries": 313}

Query | Found | BST comparisons | BST lookup median (us) | BST lookup stdev (us) | BST postings retrieval (us) | BST total (us) | B-Tree comparisons | B-Tree lookup median (us) | B-Tree lookup stdev (us) | B-Tree postings retrieval (us) | B-Tree total (us)
--- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | ---
loan | Yes | 22 | 1.488 | 0.8314 | 10.11 | 11.55 | 16 | 3.153 | 0.0742 | 10.1 | 13.35
deposit | Yes | 31 | 2.026 | 0.04543 | 9.365 | 11.35 | 18 | 3.265 | 0.08693 | 9.401 | 12.77
interest | Yes | 26 | 1.776 | 0.9731 | 12.27 | 13.95 | 15 | 2.95 | 0.06021 | 12.21 | 15.21
kyc | Yes | 25 | 1.697 | 0.06288 | 5.756 | 7.465 | 16 | 3.084 | 0.07258 | 5.763 | 8.854
liquidity | Yes | 29 | 1.952 | 0.05077 | 7.913 | 9.885 | 16 | 3.112 | 0.08451 | 7.936 | 11.15
inflation | Yes | 24 | 1.679 | 0.0483 | 5.495 | 7.304 | 10 | 2.017 | 0.05886 | 5.583 | 7.616
nominee | Yes | 18 | 1.274 | 0.08795 | 5.391 | 6.666 | 16 | 3.228 | 0.06928 | 5.426 | 8.642
fraud | Yes | 28 | 1.915 | 0.04929 | 7.872 | 9.792 | 16 | 3.218 | 0.09548 | 7.842 | 11.18
basel | Yes | 23 | 1.619 | 0.06515 | 4.657 | 6.261 | 17 | 3.228 | 0.08856 | 4.649 | 7.908
aadhaar | Yes | 19 | 1.361 | 0.08056 | 4.064 | 5.389 | 16 | 3.212 | 0.0826 | 4.073 | 7.269
kangaroo | No | 35 | 2.37 | 0.05799 | 0 | 2.37 | 17 | 3.265 | 0.7161 | 0 | 3.265
cryptocurrency | Yes | 24 | 1.684 | 0.05109 | 0.8025 | 2.325 | 18 | 3.236 | 0.06042 | 0.7865 | 3.938
zzzbank | No | 7 | 0.6315 | 0.05312 | 0 | 0.6315 | 12 | 2.884 | 0.06061 | 0 | 2.884
318414 | Yes | 20 | 1.391 | 0.05819 | 0.7925 | 2.121 | 17 | 3.229 | 1.645 | 0.779 | 3.925
16959 | Yes | 29 | 1.958 | 0.07631 | 0.985 | 2.822 | 20 | 3.505 | 0.08196 | 0.966 | 4.53
40610 | Yes | 20 | 1.359 | 0.07192 | 0.7955 | 2.056 | 16 | 3.178 | 0.06874 | 0.7855 | 3.866
9763 | Yes | 21 | 1.446 | 0.05562 | 0.8015 | 2.205 | 14 | 2.784 | 0.6135 | 0.7895 | 3.489
11139 | Yes | 23 | 1.605 | 0.05462 | 0.986 | 2.473 | 19 | 3.377 | 0.5709 | 0.9685 | 4.33
12296 | Yes | 26 | 1.778 | 0.1114 | 0.8005 | 2.427 | 21 | 3.621 | 0.08359 | 0.787 | 4.309
nakhichevan | Yes | 22 | 1.497 | 0.04979 | 0.797 | 2.236 | 17 | 3.23 | 0.1075 | 0.7735 | 3.92
668026 | Yes | 17 | 1.21 | 0.05987 | 0.7895 | 1.918 | 19 | 3.455 | 0.06939 | 0.775 | 4.194
13476 | Yes | 16 | 1.121 | 0.06638 | 0.998 | 2.018 | 21 | 3.675 | 0.07841 | 0.969 | 4.561
36769717 | Yes | 21 | 1.494 | 0.05082 | 0.7955 | 2.233 | 17 | 3.203 | 0.06882 | 0.775 | 3.905
7823 | Yes | 14 | 1.054 | 65.66 | 0.8 | 1.682 | 14 | 2.552 | 0.06303 | 0.782 | 3.35
115896 | Yes | 25 | 1.696 | 0.07593 | 0.799 | 2.382 | 17 | 3.24 | 0.07625 | 0.775 | 3.948
uniqueness | Yes | 20 | 1.352 | 0.04857 | 0.892 | 2.09 | 15 | 3.079 | 0.07289 | 0.7715 | 3.765
604373 | Yes | 20 | 1.461 | 0.05936 | 0.8005 | 2.106 | 17 | 3.073 | 0.07451 | 0.7885 | 3.838
215669 | Yes | 23 | 1.558 | 1.158 | 0.791 | 2.252 | 17 | 3.273 | 0.07367 | 0.771 | 3.905
106354 | Yes | 13 | 0.9535 | 0.04939 | 0.781 | 1.659 | 20 | 3.582 | 11.49 | 0.773 | 4.273
13029 | Yes | 26 | 1.768 | 1.235 | 0.795 | 2.564 | 21 | 3.606 | 0.08433 | 0.7835 | 4.356

Interpretation: Successful lookups (211): median BST 1.43 us vs B-Tree 3.24 us. Unsuccessful lookups (102): BST 1.51 us vs B-Tree 3.39 us. Median comparisons: BST 21, B-Tree 18. Heights: BST 42, B-Tree 9 (t = 3, random insertion order).

Inference: The BST was faster for successful lookups on this vocabulary of 122,492 terms. The B-Tree keeps the height logarithmic with multi-key nodes, so it visits far fewer nodes; the unbalanced BST depends on insertion order.

Limitations: Pure-Python implementations: per-node overhead and the in-node binary search affect absolute times, so the winner can change with the degree t, vocabulary size, insertion order and workload. Sub-microsecond differences are within timing noise.

## Q5 Tolerant retrieval

Run: 2026-12-12 13:29:55
Parameters: {"k": 3, "pairs": 23, "skipped": 0}

Method | Imperfect queries | Correct | Incorrect | Uncorrected | Correction success rate | Retrieval success after correction | Avg correction time (ms)
--- | --- | --- | --- | --- | --- | --- | ---
Edit distance (k-gram candidates, Levenshtein verification) | 23 | 22 | 1 | 0 | 0.9565 | 0.9565 | 3.492
K-gram overlap (Jaccard coefficient) | 23 | 17 | 6 | 0 | 0.7391 | 0.7391 | 3.492
Phonetic (American Soundex) | 23 | 20 | 3 | 0 | 0.8696 | 0.8696 | 1.031

Interpretation: Edit distance: 22/23 correct, 1 incorrect, 0 uncorrected; K-gram overlap: 17/23 correct, 6 incorrect, 0 uncorrected; Phonetic: 20/23 correct, 3 incorrect, 0 uncorrected. Denominator: all 23 labelled imperfect queries.

Inference: The model was tolerant: 'Edit distance (k-gram candidates, Levenshtein verification)' corrected 96% of misspellings, and 96% of corrected queries returned the same top-10 documents as the intended query (average 3.49 ms per word).

Limitations: Suggestions ignore context and are ranked by edit distance and document frequency, so a frequent but wrong word can win. Soundex needs a correct first letter and assumes English pronunciation. The test set is small and hand-made.

## Q6 Limitations

- Bundled documents are pre-extracted text; original file sizes and page images are not available, and scanned PDFs yield no text (no OCR).
- English-only preprocessing: Hindi headers in some RBI circulars are not tokenized.
- The NLTK stop-word list is generic, not tuned to banking language.
- Porter stemming over-normalizes some domain terms (e.g. 'digital' -> 'digit'); the WordNet lemmatizer uses the noun part of speech only.
- TF-IDF has no document-length normalization, so long annual reports can dominate rankings; there is no semantic understanding of intent.
- The document-level biword index cannot verify phrases of three or more terms without positional information.
- The BST is unbalanced and sensitive to insertion order; timings come from pure-Python implementations.
- Spelling correction ignores context and ranks ties by document frequency; Soundex assumes English pronunciation.
- Indexes live in Streamlit session memory: they are rebuilt per session and are not persisted across restarts.
- Only 15 labelled queries (one with no relevant documents) drafted by the assistant and verified by the student.

## Q7 Improvements

- OCR for scanned PDFs and multilingual (Hindi) preprocessing
- BM25 or length-normalized ranking and query expansion with banking synonyms (e.g. NPA = non performing assets)
- Semantic embeddings and hybrid lexical + vector retrieval
- POS-aware lemmatization and a domain stop-word list
- Context-aware spelling correction trained on the domain vocabulary
- Larger, independently labelled evaluation set
- Persistent, incremental index storage for large collections