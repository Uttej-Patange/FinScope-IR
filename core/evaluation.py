"""Relevance labels, retrieval metrics and the preprocessing experiment."""
import csv
import time
from pathlib import Path

from core import inverted_index
from core.preprocessing import process_corpus, run_pipeline
from core.search_engine import ranked_or

K = 10
LABEL_METHOD = (
    "Labels drafted by the assistant and verified by the student. A "
    "document is relevant when it discusses the query topic "
    "substantively: the topic (including variants and synonyms) is "
    "mentioned many times, or the whole document is about the topic "
    "judged from its title. Passing mentions are not relevant.")

# Each configuration changes ONE stage relative to the previous row.
EXPERIMENT_CONFIGS = [
    ("Tokenization only", dict(lowercase=False, stopwords=False,
                               hyphen="preserve", normalization="none",
                               min_length=1)),
    ("+ Lowercasing", dict(lowercase=True, stopwords=False,
                           hyphen="preserve", normalization="none",
                           min_length=1)),
    ("+ Stopword removal", dict(lowercase=True, stopwords=True,
                                hyphen="preserve", normalization="none",
                                min_length=2)),
    ("+ Hyphen split", dict(lowercase=True, stopwords=True, hyphen="split",
                            normalization="none", min_length=2)),
    ("+ Stemming", dict(lowercase=True, stopwords=True, hyphen="split",
                        normalization="stem", min_length=2)),
    ("+ Lemmatization", dict(lowercase=True, stopwords=True, hyphen="split",
                             normalization="lemma", min_length=2)),
]


def load_labels(path):
    """Read data/relevance_labels.csv into a list of query dicts."""
    with open(Path(path), encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    return [{"id": r["query_id"], "query": r["query"],
             "type": r["query_type"],
             "relevant": [d for d in r["relevant_doc_ids"].split(";") if d],
             "notes": r["notes"]} for r in rows]


def precision_at(ranking, relevant, k=K):
    return len(set(ranking[:k]) & relevant) / k


def recall_at(ranking, relevant, k=K):
    return len(set(ranking[:k]) & relevant) / len(relevant)


def f1(p, r):
    return 2 * p * r / (p + r) if p + r else 0.0


def average_precision(ranking, relevant):
    hits, total = 0, 0.0
    for rank, doc in enumerate(ranking, start=1):
        if doc in relevant:
            hits += 1
            total += hits / rank
    return total / len(relevant)


def evaluate_bundle(bundle, labels, config):
    """Per-query metrics; queries without relevant docs are skipped."""
    rows = []
    for q in labels:
        relevant = set(q["relevant"])
        if not relevant:
            continue
        terms = run_pipeline(q["query"], config)[-1]["tokens"]
        ranking = ranked_or(bundle, terms)
        p, r = precision_at(ranking, relevant), recall_at(ranking, relevant)
        rows.append({"Query ID": q["id"], "Query": q["query"],
                     "Relevant": len(relevant), "Retrieved": len(ranking),
                     f"P@{K}": p, f"R@{K}": r, f"F1@{K}": f1(p, r),
                     "AP": average_precision(ranking, relevant)})
    return rows


def _mean(rows, key):
    return sum(r[key] for r in rows) / len(rows) if rows else 0.0


def run_preprocessing_experiment(docs, labels, progress=None):
    """Score every configuration in EXPERIMENT_CONFIGS.

    Same corpus, query set, labels and retrieval model (TF-IDF ranked over
    the union of postings, cut-off K) for every configuration.
    """
    summary, detail = [], []
    for i, (name, config) in enumerate(EXPERIMENT_CONFIGS):
        if progress:
            progress(i / len(EXPERIMENT_CONFIGS), name)
        start = time.perf_counter()
        doc_tokens, _, _ = process_corpus(docs, config)
        seconds = time.perf_counter() - start
        bundle = {"inverted": inverted_index.build(doc_tokens),
                  "N": len(doc_tokens)}
        rows = evaluate_bundle(bundle, labels, config)
        for r in rows:
            detail.append({"Configuration": name, **r})
        summary.append({
            "Configuration": name,
            "Vocabulary size": len(bundle["inverted"]),
            "Tokens indexed": sum(len(t) for t in doc_tokens.values()),
            "Processing time (s)": round(seconds, 2),
            f"P@{K}": _mean(rows, f"P@{K}"),
            f"R@{K}": _mean(rows, f"R@{K}"),
            f"F1@{K}": _mean(rows, f"F1@{K}"),
            "MAP": _mean(rows, "AP"),
            "Queries evaluated": len(rows),
        })
    if progress:
        progress(1.0, "done")
    return summary, detail
