"""Query processing, retrieval, ranking, phrase search and result assembly.

`bundle` is the dict produced when the indexes are built: it holds
"inverted", "biword", "positional", "doc_tokens" and "N".
"""
import math
import time
from collections import defaultdict

from core import biword_index, positional_index
from core.preprocessing import run_pipeline

MODELS = {
    "tfidf_and": "TF-IDF ranked, all terms must match",
    "tfidf_or": "TF-IDF ranked, any term may match",
    "and": "Boolean AND (unranked)",
    "or": "Boolean OR (unranked)",
}
TFIDF_DEFINITION = (
    "score(q, d) = sum over query terms t present in d of "
    "(1 + log10 tf(t, d)) x log10(N / df(t)). tf = occurrences of t in d, "
    "df = documents containing t, N = documents in the collection. "
    "A term that occurs in every document has idf = 0 and adds nothing to "
    "the score, because it does not distinguish documents. Scores are not "
    "length-normalized and are only comparable within one query; higher "
    "means more relevant.")
DEFAULT_PHRASES = [
    "reserve bank of india", "non performing assets",
    "gross non performing assets", "capital adequacy ratio", "repo rate",
    "credit to deposit ratio", "know your customer",
    "financial literacy", "anti money laundering",
    "priority sector lending", "net interest margin", "banking sector",
]


def _ms(ns):
    return ns / 1e6


def search(bundle, query, config, model="tfidf_and"):
    """Free-text retrieval. Returns a result dict with a full trace."""
    t0 = time.perf_counter_ns()
    stages = run_pipeline(query, config)
    terms = list(dict.fromkeys(stages[-1]["tokens"]))
    t1 = time.perf_counter_ns()

    index = bundle["inverted"]
    postings = {t: index.get(t, {}) for t in terms}
    sets = [set(p) for p in postings.values()]
    if not sets:
        candidates = set()
    elif model in ("and", "tfidf_and"):
        candidates = set.intersection(*sets)
    else:
        candidates = set.union(*sets)
    t2 = time.perf_counter_ns()

    if model.startswith("tfidf"):
        n = bundle["N"]
        scored = [(d, sum((1 + math.log10(p[d])) * math.log10(n / len(p))
                          for p in postings.values() if d in p))
                  for d in candidates]
        scored.sort(key=lambda x: (-x[1], x[0]))
    else:
        scored = [(d, None) for d in sorted(candidates)]
    t3 = time.perf_counter_ns()

    results = [{"doc_id": d, "score": s,
                "matched": [t for t in terms if d in postings[t]]}
               for d, s in scored]
    return {
        "query": query, "stages": stages, "terms": terms, "model": model,
        "postings": {t: len(p) for t, p in postings.items()},
        "missing": [t for t, p in postings.items() if not p],
        "candidates": sorted(candidates), "results": results,
        "timings_ms": {"Query processing": _ms(t1 - t0),
                       "Index lookup": _ms(t2 - t1),
                       "Ranking / sorting": _ms(t3 - t2),
                       "Total": _ms(t3 - t0)},
    }


def ranked_or(bundle, terms):
    """TF-IDF ranking over the union of postings (used for evaluation)."""
    index, n = bundle["inverted"], bundle["N"]
    scores = defaultdict(float)
    for t in dict.fromkeys(terms):
        post = index.get(t, {})
        if not post:
            continue
        idf = math.log10(n / len(post))
        for d, tf in post.items():
            scores[d] += (1 + math.log10(tf)) * idf
    return sorted(scores, key=lambda d: (-scores[d], d))


def phrase(bundle, query, config):
    """Run a phrase through the biword and the positional index."""
    t0 = time.perf_counter_ns()
    stages = run_pipeline(query, config)
    terms = stages[-1]["tokens"]
    t1 = time.perf_counter_ns()
    candidates, per_pair = biword_index.search(bundle["biword"], terms)
    t2 = time.perf_counter_ns()
    hits = positional_index.phrase_match(bundle["positional"], terms)
    t3 = time.perf_counter_ns()
    verified = set(hits)
    return {
        "query": query, "stages": stages, "terms": terms,
        "pairs": [(p, sorted(d)) for p, d in per_pair],
        "candidates": sorted(candidates), "verified": sorted(verified),
        "hits": hits, "false_positives": sorted(candidates - verified),
        "timings_ms": {"Query processing": _ms(t1 - t0),
                       "Biword lookup": _ms(t2 - t1),
                       "Positional verification": _ms(t3 - t2)},
    }


def context(doc_tokens, start, length, width=6):
    """Matched phrase with `width` tokens of context on each side."""
    a = max(0, start - width)
    b = min(len(doc_tokens), start + length + width)
    return (" ".join(doc_tokens[a:start]),
            " ".join(doc_tokens[start:start + length]),
            " ".join(doc_tokens[start + length:b]))


def explain_false_positive(doc_tokens, terms):
    """Where each query biword occurs in a false-positive document."""
    rows = []
    for a, b in zip(terms, terms[1:]):
        locs = [i for i in range(len(doc_tokens) - 1)
                if doc_tokens[i] == a and doc_tokens[i + 1] == b]
        more = " ..." if len(locs) > 8 else ""
        rows.append({
            "Biword": f"{a} {b}",
            "Occurs at positions": ", ".join(map(str, locs[:8])) + more,
            "Context": " | ".join(" ".join(doc_tokens[max(0, p - 3):p + 5])
                                  for p in locs[:2]),
        })
    return rows


def _is_word(term):
    return term.isalpha() and len(term) >= 3


def mine_false_positives(bundle, limit=10):
    """Real 3-term phrases (a b c) for which the biword index is wrong."""
    bi, pos = bundle["biword"], bundle["positional"]
    followers = defaultdict(list)
    for a, b in bi:
        if _is_word(a) and _is_word(b):
            followers[a].append(b)
    found = []
    for (a, b), docs_ab in bi.items():
        if not (_is_word(a) and _is_word(b)):
            continue
        for c in followers.get(b, []):
            common = docs_ab & bi[(b, c)]
            if not common:
                continue
            true_docs = set(positional_index.phrase_match(pos, [a, b, c]))
            wrong = common - true_docs
            if wrong:
                found.append({"Phrase": f"{a} {b} {c}",
                              "Biword candidates": len(common),
                              "Verified matches": len(true_docs),
                              "False positives": len(wrong),
                              "Example document": sorted(wrong)[0]})
        if len(found) >= limit * 40:
            break
    found.sort(key=lambda r: (-r["False positives"], r["Phrase"]))
    return found[:limit]


TOY_DOCUMENTS = {
    "T1": "the repo rate was unchanged although a rate hike is expected",
    "T2": "markets reacted when the repo rate hike was announced",
}
TOY_QUERY = ["repo", "rate", "hike"]


def toy_demo():
    """Constructed example: T1 has both biwords but not the phrase."""
    tokens = {d: t.split() for d, t in TOY_DOCUMENTS.items()}
    bi = biword_index.build(tokens)
    pos = positional_index.build(tokens)
    candidates, per_pair = biword_index.search(bi, TOY_QUERY)
    hits = positional_index.phrase_match(pos, TOY_QUERY)
    return {"tokens": tokens, "pairs": [(p, sorted(d)) for p, d in per_pair],
            "candidates": sorted(candidates), "verified": sorted(hits),
            "positions": {t: pos.get(t, {}) for t in TOY_QUERY}}
