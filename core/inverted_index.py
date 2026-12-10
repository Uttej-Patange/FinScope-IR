"""Inverted index: term -> {doc_id: term frequency}."""
from collections import Counter, defaultdict


def build(doc_tokens):
    index = defaultdict(dict)
    for doc_id, tokens in doc_tokens.items():
        for term, tf in Counter(tokens).items():
            index[term][doc_id] = tf
    return dict(index)


def stats(index):
    return {"Vocabulary size": len(index),
            "Posting entries": sum(len(p) for p in index.values())}
