"""Positional index: term -> {doc_id: [positions]}."""
from collections import defaultdict


def build(doc_tokens):
    index = defaultdict(lambda: defaultdict(list))
    for doc_id, tokens in doc_tokens.items():
        for pos, term in enumerate(tokens):
            index[term][doc_id].append(pos)
    return {t: dict(p) for t, p in index.items()}


def phrase_match(index, terms):
    """Exact phrase match: {doc_id: [start positions]}.

    Term i must occur at start + i, so its positions are shifted back by i
    and intersected; a start that survives every term is a true match.
    """
    if not terms or any(t not in index for t in terms):
        return {}
    candidates = set(index[terms[0]])
    for t in terms[1:]:
        candidates &= index[t].keys()
    hits = {}
    for doc in candidates:
        starts = set(index[terms[0]][doc])
        for i, t in enumerate(terms[1:], start=1):
            starts &= {p - i for p in index[t][doc]}
            if not starts:
                break
        if starts:
            hits[doc] = sorted(starts)
    return hits


def stats(index):
    return {"Positional postings": sum(len(p) for p in index.values()),
            "Stored positions": sum(len(v) for p in index.values()
                                    for v in p.values())}
