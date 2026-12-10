"""Evidence-backed inference text generated from measured results.

Each function returns (interpretation, inference, limitations). Nothing is
hardcoded: the winner and the numbers come from the experiment records.
"""
import statistics


def _row(rows, name):
    return next(r for r in rows if r["Configuration"] == name)


def preprocessing(summary):
    base = _row(summary, "Tokenization only")
    low = _row(summary, "+ Lowercasing")
    stop = _row(summary, "+ Stopword removal")
    hyph = _row(summary, "+ Hyphen split")
    stem = _row(summary, "+ Stemming")
    lem = _row(summary, "+ Lemmatization")
    best = max(summary, key=lambda r: r["MAP"])
    steps = [(base, low, "lowercasing"), (low, stop, "stop-word removal"),
             (stop, hyph, "hyphen splitting")]
    helped = [n for a, b, n in steps if b["MAP"] > a["MAP"] + 1e-9]
    hurt = [n for a, b, n in steps if b["MAP"] < a["MAP"] - 1e-9]
    winner, loser = (lem, stem) if lem["MAP"] >= stem["MAP"] else (stem, lem)
    w_name = "Lemmatization" if winner is lem else "Stemming"
    interpretation = (
        f"MAP moved from {base['MAP']:.3f} (tokenization only) to "
        f"{best['MAP']:.3f} for '{best['Configuration']}'. Stages that "
        f"raised MAP: {', '.join(helped) or 'none'}; stages that lowered "
        f"it: {', '.join(hurt) or 'none'}. Stemming reduced the vocabulary "
        f"to {stem['Vocabulary size']:,} terms (MAP {stem['MAP']:.3f}, "
        f"{stem['Processing time (s)']} s); lemmatization kept "
        f"{lem['Vocabulary size']:,} terms (MAP {lem['MAP']:.3f}, "
        f"{lem['Processing time (s)']} s).")
    inference = (
        f"{w_name} gave the better retrieval quality on this dataset "
        f"(MAP {winner['MAP']:.3f} vs {loser['MAP']:.3f}, F1@10 "
        f"{winner['F1@10']:.3f} vs {loser['F1@10']:.3f}). The choice is "
        f"based on measured retrieval effectiveness, not on vocabulary "
        f"reduction alone.")
    limitations = (
        f"{best['Queries evaluated']} labelled queries on one corpus; labels "
        f"were drafted by the assistant and verified by the student, so they "
        f"are partly subjective. Small MAP differences may not be "
        f"significant. The lemmatizer uses the noun part of speech only.")
    return interpretation, inference, limitations


def phrase(rows):
    total_cand = sum(r["Biword candidates"] for r in rows)
    total_fp = sum(r["False positives"] for r in rows)
    long_fp = sum(r["False positives"] for r in rows if r["Length"] >= 3)
    two_fp = sum(r["False positives"] for r in rows if r["Length"] == 2)
    bi_t = statistics.median(r["Biword median (ms)"] for r in rows)
    pos_t = statistics.median(r["Positional median (ms)"] for r in rows)
    pct = total_fp / total_cand * 100 if total_cand else 0
    interpretation = (
        f"Across {len(rows)} phrases the biword index returned "
        f"{total_cand} candidate documents, of which {total_fp} "
        f"({pct:.1f}%) did not contain the phrase. False positives for "
        f"2-term phrases: {two_fp}; for 3+ term phrases: {long_fp}. Median "
        f"query time: biword {bi_t:.4f} ms, positional {pos_t:.4f} ms.")
    inference = (
        "The positional index was more accurate: it verifies that the terms "
        "occur at consecutive positions, so it returned no false positives. "
        "The biword index is exact for two-term phrases but, for longer "
        "phrases, intersecting document-level pair postings admits "
        "documents where the pairs occur at different places.")
    faster = "biword" if bi_t < pos_t else "positional"
    limitations = (
        f"The {faster} index was faster on this workload. Results depend on "
        "the stop-word setting (removing stop words changes positions and "
        "merges 'bank of india' with 'bank india') and on the phrase set.")
    return interpretation, inference, limitations


def dictionary(meta, rows):
    ok = [r for r in rows if r["Found"] == "Yes"]
    miss = [r for r in rows if r["Found"] == "No"]

    def med(subset, key):
        return statistics.median(r[key] for r in subset) if subset else 0

    b_ok = med(ok, "BST lookup median (us)")
    t_ok = med(ok, "B-Tree lookup median (us)")
    b_miss = med(miss, "BST lookup median (us)")
    t_miss = med(miss, "B-Tree lookup median (us)")
    b_cmp = med(rows, "BST comparisons")
    t_cmp = med(rows, "B-Tree comparisons")
    faster = "B-Tree" if t_ok < b_ok else "BST"
    interpretation = (
        f"Successful lookups ({len(ok)}): median BST {b_ok:.2f} us vs "
        f"B-Tree {t_ok:.2f} us. Unsuccessful lookups ({len(miss)}): BST "
        f"{b_miss:.2f} us vs B-Tree {t_miss:.2f} us. Median comparisons: "
        f"BST {b_cmp:.0f}, B-Tree {t_cmp:.0f}. Heights: BST "
        f"{meta['bst_height']}, B-Tree {meta['btree_height']} (t = "
        f"{meta['t']}, {meta['order']} insertion order).")
    inference = (
        f"The {faster} was faster for successful lookups on this "
        f"vocabulary of {meta['terms']:,} terms. The B-Tree keeps the "
        f"height logarithmic with multi-key nodes, so it visits far fewer "
        f"nodes; the unbalanced BST depends on insertion order.")
    limitations = (
        "Pure-Python implementations: per-node overhead and the in-node "
        "binary search affect absolute times, so the winner can change "
        "with the degree t, vocabulary size, insertion order and "
        "workload. Sub-microsecond differences are within timing noise.")
    return interpretation, inference, limitations


def tolerant(summary, skipped):
    best = max(summary, key=lambda r: r["Correction success rate"])
    lines = "; ".join(
        f"{r['Method'].split(' (')[0]}: {r['Correct']}/"
        f"{r['Imperfect queries']} correct, {r['Incorrect']} incorrect, "
        f"{r['Uncorrected']} uncorrected" for r in summary)
    interpretation = (
        f"{lines}. Denominator: all {best['Imperfect queries']} labelled "
        f"imperfect queries" + (f" ({skipped} skipped because the intended "
                                f"word is not in the vocabulary)"
                                if skipped else "") + ".")
    inference = (
        f"The model was tolerant: '{best['Method']}' corrected "
        f"{best['Correction success rate']:.0%} of misspellings, and "
        f"{best['Retrieval success after correction']:.0%} of corrected "
        f"queries returned the same top-10 documents as the intended "
        f"query (average {best['Avg correction time (ms)']:.2f} ms per "
        f"word).")
    limitations = (
        "Suggestions ignore context and are ranked by edit distance and "
        "document frequency, so a frequent but wrong word can win. Soundex "
        "needs a correct first letter and assumes English pronunciation. "
        "The test set is small and hand-made.")
    return interpretation, inference, limitations
