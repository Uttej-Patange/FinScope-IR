"""Biword index: (term_i, term_i+1) -> set of doc ids."""
from collections import defaultdict


def build(doc_tokens):
    index = defaultdict(set)
    for doc_id, tokens in doc_tokens.items():
        for pair in zip(tokens, tokens[1:]):
            index[pair].add(doc_id)
    return dict(index)


def search(index, terms):
    """Phrase query by intersecting the postings of consecutive pairs.

    Exact for two terms. For three or more terms the result is a SUPERSET
    of the true answer: the pairs may occur at unrelated places in a
    document. Returns (candidate doc ids, [(pair, postings), ...]).
    """
    pairs = list(zip(terms, terms[1:]))
    if not pairs:
        return set(), []
    per_pair = [(p, index.get(p, set())) for p in pairs]
    candidates = set.intersection(*(set(docs) for _, docs in per_pair))
    return candidates, per_pair


def stats(index):
    return {"Biword entries": len(index),
            "Biword postings": sum(len(d) for d in index.values())}
