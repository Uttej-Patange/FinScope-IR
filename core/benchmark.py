"""Repeated timing and comparison methodology (spec 15.4).

Every operation is timed with time.perf_counter_ns() once per repetition
after one warm-up call; the median is reported (mean and standard
deviation are kept). Construction, lookup and posting retrieval are timed
separately and no UI work happens inside a timed section.
"""
import random
import statistics
import time

from core import biword_index, positional_index
from core.bst import BST
from core.btree import BTree
from core.preprocessing import run_pipeline

DICTIONARY_QUERIES = ["loan", "deposit", "interest", "kyc", "liquidity",
                      "inflation", "nominee", "fraud", "basel", "aadhaar",
                      "kangaroo", "cryptocurrency", "zzzbank"]


def timed(fn, repeats):
    """Return {median_ns, mean_ns, stdev_ns} over `repeats` calls."""
    fn()
    samples = []
    for _ in range(repeats):
        start = time.perf_counter_ns()
        fn()
        samples.append(time.perf_counter_ns() - start)
    return {"median_ns": statistics.median(samples),
            "mean_ns": statistics.fmean(samples),
            "stdev_ns": statistics.pstdev(samples)}


def build_trees(index, t=3, order="random", seed=42):
    """Build a BST and a B-Tree over the same (term, postings) items."""
    items = sorted(index.items())
    if order == "random":
        random.Random(seed).shuffle(items)
    out = {"order": order, "t": t, "terms": len(items)}
    for name, tree in (("bst", BST()), ("btree", BTree(t))):
        start = time.perf_counter_ns()
        for key, value in items:
            tree.insert(key, value)
        out[name] = tree
        out[f"{name}_build_ms"] = (time.perf_counter_ns() - start) / 1e6
    return out


def retrieve_postings(postings, names):
    """Posting-list retrieval after a successful lookup."""
    ranked = sorted(postings.items(), key=lambda x: -x[1])
    return [(d, names.get(d, d), tf) for d, tf in ranked]


def dictionary_benchmark(trees, queries, names, repeats):
    """Lookup, posting retrieval and total time for each query."""
    rows = []
    for q in queries:
        row = {"Query": q}
        for label, tree in (("BST", trees["bst"]), ("B-Tree", trees["btree"])):
            value, comparisons = tree.search(q)
            lookup = timed(lambda: tree.search(q), repeats)
            row["Found"] = "Yes" if value is not None else "No"
            row[f"{label} comparisons"] = comparisons
            row[f"{label} lookup median (us)"] = lookup["median_ns"] / 1000
            row[f"{label} lookup stdev (us)"] = lookup["stdev_ns"] / 1000
            if value is not None:
                post = timed(lambda: retrieve_postings(value, names), repeats)
                total = timed(lambda: retrieve_postings(tree.search(q)[0],
                                                        names), repeats)
                row[f"{label} postings retrieval (us)"] = (
                    post["median_ns"] / 1000)
                row[f"{label} total (us)"] = total["median_ns"] / 1000
            else:
                row[f"{label} postings retrieval (us)"] = 0.0
                row[f"{label} total (us)"] = lookup["median_ns"] / 1000
        rows.append(row)
    return rows


def workload(vocab, kind, size, seed=7):
    """Successful (sampled terms) or unsuccessful (absent terms) queries."""
    rnd = random.Random(seed)
    sample = rnd.sample(sorted(vocab), min(size, len(vocab)))
    if kind == "successful":
        return sample
    absent = [w + "qx" for w in sample]
    return [w for w in absent if w not in vocab]


def phrase_experiment(bundle, phrases, config, repeats=20):
    """Biword candidates vs positional verified matches for each phrase."""
    rows = []
    for phrase in phrases:
        terms = run_pipeline(phrase, config)[-1]["tokens"]
        if len(terms) < 2:
            continue
        candidates, _ = biword_index.search(bundle["biword"], terms)
        hits = positional_index.phrase_match(bundle["positional"], terms)
        bi_t = timed(lambda: biword_index.search(bundle["biword"], terms),
                     repeats)
        pos_t = timed(lambda: positional_index.phrase_match(
            bundle["positional"], terms), repeats)
        verified = set(hits)
        rows.append({
            "Phrase": phrase, "Processed terms": " ".join(terms),
            "Length": len(terms),
            "Biword candidates": len(candidates),
            "Positional verified": len(verified),
            "False positives": len(candidates - verified),
            "Biword median (ms)": bi_t["median_ns"] / 1e6,
            "Positional median (ms)": pos_t["median_ns"] / 1e6,
        })
    return rows
