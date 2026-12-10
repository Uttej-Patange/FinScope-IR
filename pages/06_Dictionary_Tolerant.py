"""Page 6 - Dictionary search (BST vs B-Tree) and tolerant retrieval."""
import random
import statistics

import pandas as pd
import streamlit as st

from core import benchmark as bm
from core import search_engine as se
from core import tolerant_retrieval as tr
from core.bst import BST
from core.btree import BTree
from core.preprocessing import preprocess
from utils import charts, insights
from utils.components import (bst_full_dot, bst_path_dot, btree_full_dot,
                              btree_path_dot, inference_panel, page_header,
                              section)
from utils.session_state import (add_search_history, log_activity,
                                 record_experiment, tolerant_structures)
from utils.validators import require_indexes

US = " (us)"

page_header("Dictionary & Tolerant Retrieval",
            "Compare BST and B-Tree dictionary lookup and handle imperfect "
            "queries.")
require_indexes()
ss = st.session_state
b = ss.bundle
names = {d["doc_id"]: d["filename"] for d in ss.documents}
tab_dict, tab_tol = st.tabs(["Dictionary Search: BST vs B-Tree",
                             "Tolerant Retrieval"])


def key_for(text):
    """Dictionary keys are index terms, so queries are preprocessed."""
    terms = preprocess(text, b["config"])
    return terms[0] if terms else text.strip().lower()


# ==========================================================================
# Dictionary search
# ==========================================================================
with tab_dict:
    trees = ss.trees
    if trees and trees["index_built_at"] != b["built_at"]:
        trees = ss.trees = None
    c = st.columns([1, 1, 2])
    t = c[0].selectbox("B-Tree minimum degree t", [2, 3, 4, 5, 10],
                       index=1, help="Each node holds t-1 to 2t-1 keys.")
    c[1].markdown("**Insertion order**<br>Random shuffle (seed 42)",
                  unsafe_allow_html=True)
    if c[2].button("Build dictionary trees", type="primary"):
        with st.spinner("Inserting every vocabulary term into both trees "
                        "..."):
            trees = bm.build_trees(b["inverted"], t, "random")
        trees["index_built_at"] = b["built_at"]
        trees["bst_height"] = trees["bst"].height()
        trees["btree_height"] = trees["btree"].height()
        trees["btree_nodes"] = trees["btree"].node_count()
        ss.trees = trees
        log_activity("Dictionary trees built",
                     f"{trees['terms']:,} terms, B-Tree t={t}")
    if not trees:
        st.info("Build the trees to compare dictionary lookup. Both trees "
                "use the vocabulary of the current inverted index.")
    else:
        section("Dictionary construction summary")
        st.dataframe(pd.DataFrame([
            {"Structure": "Binary Search Tree (unbalanced)",
             "Terms": trees["bst"].size, "Nodes": trees["bst"].size,
             "Height": trees["bst_height"], "Keys per node": "1",
             "Construction (ms)": round(trees["bst_build_ms"], 1)},
            {"Structure": f"B-Tree (t = {trees['t']})",
             "Terms": trees["btree"].size, "Nodes": trees["btree_nodes"],
             "Height": trees["btree_height"],
             "Keys per node": f"{trees['t'] - 1}-{2 * trees['t'] - 1}",
             "Construction (ms)": round(trees["btree_build_ms"], 1)},
        ]), hide_index=True, width="stretch")
        st.caption(f"Vocabulary size {trees['terms']:,}; insertion order: "
                   f"{trees['order']} (seed 42). The BST is not "
                   "self-balancing, so its shape depends on insertion "
                   "order.")

        section("Structure on a 15-term sample",
                "Small trees built with the same code so the shape is "
                "readable. Left child < key < right child; B-Tree nodes "
                "hold several sorted keys.")
        sample = random.Random(1).sample(sorted(b["inverted"]), 15)
        small_bst, small_bt = BST(), BTree(trees["t"])
        for w in sample:
            small_bst.insert(w, None)
            small_bt.insert(w, None)
        g1, g2 = st.columns(2)
        g1.graphviz_chart(bst_full_dot(small_bst.root))
        g2.graphviz_chart(btree_full_dot(small_bt.root))

        section("Look up a term")
        word = st.text_input("Term", "liquidity")
        key = key_for(word)
        st.caption(f"Dictionary key after preprocessing: `{key}`")
        left, right = st.columns(2)
        for col, label, tree, dot in (
                (left, "BST", trees["bst"], bst_path_dot),
                (right, "B-Tree", trees["btree"], btree_path_dot)):
            value, comps = tree.search(key)
            timing = bm.timed(lambda: tree.search(key), 300)
            path, found = tree.search_path(key)
            with col:
                with st.container(border=True):
                    st.markdown(f"**{label}**: "
                                f"{'found' if found else 'not found'} | "
                                f"{len(path)} nodes visited | {comps} key "
                                f"comparisons | median lookup "
                                f"{timing['median_ns'] / 1000:.2f} us")
                    if label == "B-Tree":
                        keys_seen = sum(len(n.keys) for n, _ in path)
                        st.caption(f"Keys held by the visited nodes: "
                                   f"{keys_seen}; binary search inside each "
                                   "node.")
                    st.graphviz_chart(dot(path, found, key))
                    if value:
                        st.caption(f"Posting list: {len(value)} documents")

        section("Benchmark")
        c = st.columns(4)
        use_pre = c[0].checkbox("Predefined banking queries", True)
        n_ok = c[1].number_input("Random successful lookups", 0, 2000, 200,
                                 step=50)
        n_miss = c[2].number_input("Random unsuccessful lookups", 0, 2000,
                                   100, step=50)
        reps = c[3].number_input("Repetitions per lookup", 5, 500, 50,
                                 step=5)
        shuffle = st.checkbox("Shuffle query order", False)
        empty = not use_pre and n_ok == 0 and n_miss == 0
        if empty:
            st.caption("Select at least one workload (predefined queries "
                       "or random lookups) to run the benchmark.")
        if st.button("Run benchmark", type="primary", disabled=empty):
            queries = [key_for(q) for q in bm.DICTIONARY_QUERIES] \
                if use_pre else []
            queries += bm.workload(b["inverted"], "successful", n_ok)
            queries += bm.workload(b["inverted"], "unsuccessful", n_miss)
            if shuffle:
                random.Random(3).shuffle(queries)
            with st.spinner(f"Timing {len(queries)} lookups x {reps} "
                            "repetitions on both trees ..."):
                rows = bm.dictionary_benchmark(trees, queries, names,
                                               int(reps))
            meta = {"t": trees["t"], "order": trees["order"],
                    "terms": trees["terms"],
                    "bst_height": trees["bst_height"],
                    "btree_height": trees["btree_height"],
                    "bst_build_ms": trees["bst_build_ms"],
                    "btree_build_ms": trees["btree_build_ms"],
                    "repetitions": int(reps), "timer": "perf_counter_ns",
                    "aggregation": "median", "queries": len(queries)}
            record_experiment("dictionary", "BST vs B-Tree dictionary",
                              meta, rows)
        exp = ss.experiments.get("dictionary")
        if exp and exp["params"]["t"] == trees["t"]:
            rows, meta = exp["summary"], exp["params"]
            df = pd.DataFrame(rows)
            st.caption(f"{meta['queries']} lookups, {meta['repetitions']} "
                       f"repetitions each, median of perf_counter_ns "
                       f"samples after one warm-up call; run "
                       f"{exp['timestamp']}.")
            pre = df[df["Query"].isin([key_for(q) for q in
                                       bm.DICTIONARY_QUERIES])]
            st.dataframe(pre if len(pre) else df.head(20), hide_index=True,
                         width="stretch")
            groups = []
            for found, label in (("Yes", "Successful"),
                                 ("No", "Unsuccessful")):
                part = df[df["Found"] == found]
                if len(part):
                    groups.append({
                        "Workload": f"{label} ({len(part)})",
                        "BST": part["BST lookup median" + US].median(),
                        "B-Tree": part["B-Tree lookup median" + US]
                        .median(),
                        "BST comparisons": part["BST comparisons"].median(),
                        "B-Tree comparisons":
                            part["B-Tree comparisons"].median()})
            gdf = pd.DataFrame(groups)
            g1, g2 = st.columns(2)
            g1.plotly_chart(charts.grouped_bar(
                gdf, "Workload", ["BST", "B-Tree"],
                "Median lookup time", "Workload", "Microseconds"),
                width="stretch")
            g2.plotly_chart(charts.grouped_bar(
                gdf, "Workload", ["BST comparisons", "B-Tree comparisons"],
                "Median key comparisons", "Workload", "Comparisons",
                names=["BST", "B-Tree"]), width="stretch")
            st.dataframe(gdf.round(3), hide_index=True, width="stretch")

            ok = df[df["Found"] == "Yes"]
            if len(ok):
                section("Retrieval time distinction (successful lookups)")
                st.dataframe(pd.DataFrame([
                    {"Operation": op,
                     "BST median (us)": ok[f"BST {col}" + US].median(),
                     "B-Tree median (us)": ok[f"B-Tree {col}" + US]
                     .median()}
                    for op, col in (
                        ("1. Dictionary lookup", "lookup median"),
                        ("2. Posting-list retrieval after lookup",
                         "postings retrieval"),
                        ("3. Complete search (lookup + retrieval)",
                         "total"))]).round(3), hide_index=True,
                    width="stretch")
            st.plotly_chart(charts.grouped_bar(
                pd.DataFrame([{"Phase": "Construction",
                               "BST": meta["bst_build_ms"],
                               "B-Tree": meta["btree_build_ms"]}]),
                "Phase", ["BST", "B-Tree"], "Construction time",
                "Phase", "Milliseconds"), width="stretch")
            section("Inference")
            inference_panel(*insights.dictionary(meta, rows))

        with st.expander("Worst case: alphabetical insertion order"):
            st.caption("A BST built from sorted keys degenerates into a "
                       "linked list (height = number of terms). Building it "
                       "is O(n^2), so an evenly spaced subset of the "
                       "vocabulary is used.")
            n = st.slider("Subset size", 500, 3000, 1500, step=500)
            if st.button("Run worst-case comparison"):
                vocab = sorted(b["inverted"])
                subset = vocab[::max(1, len(vocab) // n)][:n]
                sub = bm.build_trees({w: b["inverted"][w] for w in subset},
                                     trees["t"], "sorted")
                probe = random.Random(4).sample(subset, min(100, n))
                med = {lbl: statistics.median(
                    bm.timed(lambda: tree.search(w), 10)["median_ns"]
                    for w in probe) / 1000
                    for lbl, tree in (("BST", sub["bst"]),
                                      ("B-Tree", sub["btree"]))}
                st.dataframe(pd.DataFrame([
                    {"Structure": "BST (sorted insertion)",
                     "Height": sub["bst"].height(),
                     "Median lookup (us)": med["BST"],
                     "Construction (ms)": sub["bst_build_ms"]},
                    {"Structure": f"B-Tree (t = {trees['t']})",
                     "Height": sub["btree"].height(),
                     "Median lookup (us)": med["B-Tree"],
                     "Construction (ms)": sub["btree_build_ms"]},
                ]).round(3), hide_index=True, width="stretch")

# ==========================================================================
# Tolerant retrieval
# ==========================================================================
with tab_tol:
    k = st.radio("k for the k-gram index", [2, 3], index=1,
                 horizontal=True)
    tol = tolerant_structures(k)
    st.caption(f"Vocabulary: {len(tol['vocab']):,} indexed surface terms "
               f"(before stemming/lemmatization) | {len(tol['kgram']):,} "
               f"distinct {k}-grams with '$' boundary padding | "
               f"{len(tol['soundex']):,} Soundex codes")
    method = st.selectbox("Correction method", list(tr.METHODS),
                          format_func=tr.METHODS.get)

    if method == "wildcard":
        st.markdown(tr.WILDCARD_SEMANTICS)
        pattern = st.text_input("Wildcard pattern", "reg*tion").lower()
        grams, cands, matches = tr.wildcard(pattern, tol)
        m = st.columns(4)
        m[0].metric("k-grams used", len(grams))
        m[1].metric("Candidates from k-gram index", len(cands))
        m[2].metric("Rejected by post-filter", len(cands) - len(matches))
        m[3].metric("Terms matched", len(matches))
        st.write("k-grams: " + " ".join(f"`{g}`" for g in grams))
        docs = set()
        for term in matches:
            for idx_term in preprocess(term, b["config"]):
                docs |= set(b["inverted"].get(idx_term, {}))
        st.dataframe(pd.DataFrame([{"Term": w,
                                    "Document frequency": tol["vocab"][w]}
                                   for w in matches]),
                     hide_index=True, width="stretch")
        st.markdown(f"**{len(docs)} documents** contain at least one "
                    "matched term.")
        st.dataframe(pd.DataFrame([{"Document ID": d,
                                    "Document": names.get(d, d)}
                                   for d in sorted(docs)]),
                     hide_index=True, width="stretch")
    else:
        if method == "soundex":
            st.caption(tr.SOUNDEX_NOTE)
        query = st.text_input("Imperfect query", "intrest rate on depost")
        max_d = st.slider("Maximum edit distance", 1, 4, 2,
                          disabled=method != "edit")
        chosen = []
        for pos, word in enumerate(query.lower().split()):
            if word in tol["vocab"]:
                st.markdown(f"`{word}`: in vocabulary, kept")
                chosen.append(word)
                continue
            rows, pool = tr.suggest(word, tol, method, max_d, top=5)
            with st.container(border=True):
                st.markdown(f"`{word}`: not in vocabulary; {pool} "
                            "candidates generated, "
                            f"{len(rows)} shown after verification")
                if not rows:
                    st.warning("No correction candidate; the word is kept "
                               "unchanged.")
                    chosen.append(word)
                    continue
                st.dataframe(pd.DataFrame(rows), hide_index=True,
                             width="stretch")
                pick = st.selectbox(f"Use for '{word}'",
                                    [r["Term"] for r in rows] + [word],
                                    key=f"w_use_{pos}_{word}_{method}")
                chosen.append(pick)
                with st.expander("K-gram candidate generation and edit "
                                 "distance"):
                    grams = tr.kgrams(word, k)
                    st.dataframe(pd.DataFrame([
                        {"k-gram": g,
                         "Posting list size": len(tol["kgram"].get(g, ())),
                         "Sample terms": ", ".join(sorted(
                             tol["kgram"].get(g, ()))[:6])}
                        for g in grams]), hide_index=True, width="stretch")
                    st.caption("Candidates share k-grams with the word "
                               "(Jaccard >= 0.3); edit distance then "
                               "verifies and ranks them. Ties: higher "
                               "document frequency first.")
                    target = rows[0]["Term"]
                    st.markdown(f"Levenshtein table `{word}` -> "
                                f"`{target}` (insertion, deletion, "
                                "substitution cost 1)")
                    # Labels carry the position: letters can repeat
                    st.dataframe(pd.DataFrame(
                        tr.edit_matrix(word, target),
                        index=["0 #"] + [f"{i} {c}" for i, c in
                                         enumerate(word, start=1)],
                        columns=["0 #"] + [f"{j} {c}" for j, c in
                                           enumerate(target, start=1)]))
        corrected = " ".join(chosen)
        st.markdown(f"Original: `{query}`  ->  Suggested corrected query: "
                    f"**`{corrected}`**")
        if st.button("Search using corrected query", type="primary",
                     disabled=not corrected.strip()):
            res = se.search(b, corrected, b["config"], "tfidf_and")
            ss.tolerant_result = res
            add_search_history(corrected, "Tolerant + TF-IDF",
                               len(res["results"]),
                               res["timings_ms"]["Total"], corrected=True)
            log_activity("Tolerant query", f"'{query}' -> '{corrected}'")
        res = ss.get("tolerant_result")
        if res:
            st.markdown(f"**{len(res['results'])} documents** for "
                        f"`{res['query']}` "
                        f"({res['timings_ms']['Total']:.3f} ms)")
            st.dataframe(pd.DataFrame([
                {"Rank": i, "Document ID": r["doc_id"],
                 "Document": names.get(r["doc_id"]),
                 "TF-IDF score": round(r["score"], 3)}
                for i, r in enumerate(res["results"][:10], start=1)]),
                hide_index=True, width="stretch")

    section("Tolerant retrieval evaluation")
    st.caption(f"{len(tr.TEST_PAIRS)} labelled misspellings of banking "
               "terms. Success rate denominator: all evaluated pairs. "
               "Retrieval success: the corrected word returns the same "
               "top-10 documents as the intended word.")
    if st.button("Run tolerant retrieval evaluation"):
        def top10(text):
            found = se.search(b, text, b["config"], "tfidf_and")["results"]
            return [r["doc_id"] for r in found[:10]]
        with st.spinner("Correcting and searching ..."):
            summary, detail, skipped = tr.evaluate(tol, top10)
        record_experiment("tolerant", "Tolerant retrieval",
                          {"k": k, "pairs": len(tr.TEST_PAIRS),
                           "skipped": skipped}, summary, detail)
    exp = ss.experiments.get("tolerant")
    if exp:
        st.dataframe(pd.DataFrame(exp["summary"]).style.format({
            "Correction success rate": "{:.1%}",
            "Retrieval success after correction": "{:.1%}",
            "Avg correction time (ms)": "{:.3f}"}),
            hide_index=True, width="stretch")
        with st.expander("Per-query results"):
            st.dataframe(pd.DataFrame(exp["detail"]), hide_index=True,
                         width="stretch")
        inference_panel(*insights.tolerant(exp["summary"],
                                           exp["params"]["skipped"]))
