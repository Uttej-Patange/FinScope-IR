"""Page 5 - Search Workbench: free-text and phrase search with a trace."""
import pandas as pd
import streamlit as st

from core import search_engine as se
from core.preprocessing import config_label, preprocess
from utils.components import page_header, result_card, section
from utils.formatters import snippet
from utils.session_state import add_search_history, log_activity
from utils.validators import require_indexes

EXAMPLES = ["repo rate", "non performing assets", "know your customer",
            "digital payments", "deposit insurance", "msme lending",
            "capital adequacy ratio", "climate risk"]

page_header("Search Workbench", "Search across your indexed document "
                                "collection using different retrieval "
                                "techniques.")
require_indexes()
ss = st.session_state
b = ss.bundle
by_id = {d["doc_id"]: d for d in ss.documents}
examples = [e for e in EXAMPLES
            if all(t in b["inverted"] for t in preprocess(e, b["config"]))]

if "w_query" not in ss:
    ss.w_query = ""
# A widget's value can only be set before it is drawn, so buttons store
# the new query here and trigger a rerun.
if "pending_query" in ss:
    ss.w_query = ss.pop("pending_query")


def _set_query(text, run=True):
    ss.pending_query = text
    ss.run_search = run


# --------------------------------------------------------------------------
# Input and configuration
# --------------------------------------------------------------------------
with st.container(border=True, key="w_search_box"):
    # A form submits on Enter as well as on the Search button.
    with st.form("w_search_form", border=False):
        row = st.columns([6, 1, 1], vertical_alignment="bottom")
        row[0].text_input("Search query", key="w_query",
                          placeholder="e.g. non performing assets")
        if row[1].form_submit_button("Search", type="primary",
                                     width="stretch"):
            ss.run_search = True
        clear = row[2].form_submit_button("Clear", width="stretch")
    if clear:
        ss.pop("last_search", None)
        _set_query("", run=False)
        st.rerun()
    pick = st.pills("Example queries (from this collection)", examples,
                    key="w_example_pick")
    if pick and pick != ss.get("last_pick"):
        ss.last_pick = pick
        _set_query(pick)
        st.rerun()
    c = st.columns(4)
    qtype = c[0].radio("Query type", ["Free text", "Phrase"],
                       horizontal=True)
    model = c[1].selectbox("Retrieval model", list(se.MODELS),
                           format_func=se.MODELS.get,
                           disabled=qtype == "Phrase")
    top_k = c[2].selectbox("Top K", [5, 10, 20, 50], index=1)
    sort = c[3].selectbox("Sort results by", ["Relevance", "Document ID"])
    st.caption(f"Preprocessing (active index configuration): "
               f"`{config_label(b['config'])}`. Phrase mode compares the "
               "biword and positional indexes.")

with st.expander("How TF-IDF scores are computed"):
    st.markdown(se.TFIDF_DEFINITION)

if ss.get("run_search") and ss.w_query.strip():
    ss.run_search = False
    if qtype == "Free text":
        res = se.search(b, ss.w_query, b["config"], model)
        res["kind"] = "free"
        method = se.MODELS[model]
        latency, count = res["timings_ms"]["Total"], len(res["results"])
    else:
        res = se.phrase(b, ss.w_query, b["config"])
        res["kind"] = "phrase"
        method = "Phrase: biword vs positional"
        latency = sum(res["timings_ms"].values())
        count = len(res["verified"])
    ss.last_search = res
    add_search_history(ss.w_query, method, count, latency)
    log_activity("Search executed", f"'{ss.w_query}' ({method}), "
                 f"{count} results")

res = ss.get("last_search")
if not res:
    st.info("Enter a query and press Search, or pick an example query.")
else:
    words = res["stages"][2]["tokens"]      # stop-word filtered surface

    def trace(extra):
        with st.expander("Query processing trace", expanded=False):
            steps = [(s["stage"], " ".join(s["tokens"]) or "(empty)")
                     for s in res["stages"]]
            rows = [("1. Original query", res["query"])]
            rows += [(f"{i}. {name}", toks)
                     for i, (name, toks) in enumerate(steps, start=2)]
            rows += extra
            st.dataframe(pd.DataFrame(rows, columns=["Step", "Output"]),
                         hide_index=True, width="stretch")

    def cards(items):
        for rank, (doc_id, score, matched) in enumerate(items, start=1):
            doc = by_id[doc_id]
            result_card(rank, doc, score, matched,
                        snippet(doc["raw_text"], words))
            c1, c2 = st.columns([1, 4])
            if c1.button("Open in Library", key=f"w_open_{doc_id}"):
                ss.selected_doc = doc_id
                st.switch_page("pages/02_Document_Library.py")
            with c2.expander("Preview document"):
                st.text(doc["raw_text"][:2500])

    if res["kind"] == "free":
        results = res["results"]
        if sort == "Document ID":
            results = sorted(results, key=lambda r: r["doc_id"])
        shown = results[:top_k]
        section("Search summary")
        m = st.columns(4)
        m[0].metric("Matching documents", len(results))
        m[1].metric("Displayed", len(shown))
        m[2].metric("Total time", f"{res['timings_ms']['Total']:.3f} ms")
        m[3].metric("Processed terms", len(res["terms"]))
        st.caption(f"Original: `{res['query']}` | processed: "
                   f"`{' '.join(res['terms']) or '(nothing left)'}` | "
                   f"method: {se.MODELS[res['model']]}")
        st.dataframe(pd.DataFrame([
            {"Stage": k, "Time (ms)": round(v, 4)}
            for k, v in res["timings_ms"].items()]), hide_index=True)
        if res["missing"]:
            st.warning("Not in the index: "
                       + ", ".join(res["missing"])
                       + ". Try the Tolerant Retrieval page for spelling "
                         "suggestions.")
        trace([
            ("7. Index lookup", ", ".join(f"{t}: df={n}" for t, n in
                                          res["postings"].items())),
            ("8. Candidate document IDs",
             f"{len(res['candidates'])}: "
             + ", ".join(res["candidates"][:25])),
            ("9. Ranking", "TF-IDF scores" if res["model"].startswith(
                "tfidf") else "none (Boolean, sorted by document ID)"),
            ("10. Final result list", ", ".join(r["doc_id"]
                                                for r in shown)),
        ])
        section(f"Results ({len(shown)} of {len(results)})")
        if not shown:
            st.info("No document matches this query.")
        cards([(r["doc_id"], r["score"], r["matched"]) for r in shown])
    else:
        section("Phrase query comparison")
        if len(res["terms"]) < 2:
            st.warning("After preprocessing the query has fewer than two "
                       "terms, so it is not a phrase.")
        else:
            left, right = st.columns(2)
            with left:
                with st.container(border=True):
                    st.markdown("**Biword index**")
                    st.dataframe(pd.DataFrame([
                        {"Pair": " ".join(p), "Documents": len(d),
                         "Posting list": ", ".join(d[:12])}
                        for p, d in res["pairs"]]), hide_index=True,
                        width="stretch")
                    st.markdown(f"Candidate intersection: "
                                f"**{len(res['candidates'])}** documents "
                                f"in {res['timings_ms']['Biword lookup']:.4f}"
                                " ms")
            with right:
                with st.container(border=True):
                    st.markdown("**Positional index**")
                    st.dataframe(pd.DataFrame([
                        {"Document": d, "Start positions":
                         ", ".join(map(str, p[:10]))}
                        for d, p in res["hits"].items()]),
                        hide_index=True, width="stretch")
                    t = res["timings_ms"]["Positional verification"]
                    st.markdown(f"Verified phrase matches: "
                                f"**{len(res['verified'])}** documents in "
                                f"{t:.4f} ms")
            st.dataframe(pd.DataFrame([
                {"Metric": "Candidate documents",
                 "Biword": len(res["candidates"]),
                 "Positional": len(res["verified"])},
                {"Metric": "Verified phrase matches",
                 "Biword": len(set(res["candidates"])
                               & set(res["verified"])),
                 "Positional": len(res["verified"])},
                {"Metric": "False positives",
                 "Biword": len(res["false_positives"]), "Positional": 0},
                {"Metric": "Query time (ms)",
                 "Biword": round(res["timings_ms"]["Biword lookup"], 4),
                 "Positional": round(
                     res["timings_ms"]["Positional verification"], 4)},
            ]), hide_index=True, width="stretch")
            if res["false_positives"]:
                st.error(f"{len(res['false_positives'])} biword "
                         "candidate(s) do not contain the phrase: "
                         + ", ".join(res["false_positives"]))
                d = st.selectbox("Why was this candidate rejected?",
                                 res["false_positives"])
                st.dataframe(pd.DataFrame(se.explain_false_positive(
                    b["doc_tokens"][d], res["terms"])), hide_index=True,
                    width="stretch")
                st.caption("Every pair occurs in the document, but at "
                           "different positions, so they never form the "
                           "continuous phrase. Positional verification "
                           "rejects it.")
            elif len(res["terms"]) == 2:
                st.success("A two-term phrase is a single biword, so both "
                           "indexes agree.")
            else:
                st.success("No false positives for this phrase.")
            trace([("7. Biword candidates", ", ".join(res["candidates"])),
                   ("8. Positional verification",
                    ", ".join(res["verified"])),
                   ("9. Final result list", ", ".join(res["verified"]))])
            section(f"Verified results ({len(res['verified'])})")
            hits = sorted(res["hits"].items(), key=lambda x: -len(x[1]))
            cards([(d, None, res["terms"]) for d, _ in hits[:top_k]])

# --------------------------------------------------------------------------
# False-positive demonstration
# --------------------------------------------------------------------------
section("False-positive demonstration",
        "A document-level biword index records only that a pair occurs "
        "somewhere in a document. A two-term query can be exact; longer "
        "phrases lose the relationship between the pairs.")
toy = se.toy_demo()
with st.container(border=True):
    st.markdown("**Constructed example** (query `repo rate hike`)")
    for d, toks in toy["tokens"].items():
        st.markdown(f"- `{d}`: {' '.join(toks)}")
    st.markdown(
        "Biword pairs: "
        + "; ".join(f"`{' '.join(p)}` in {d}" for p, d in toy["pairs"])
        + f". Biword candidates: **{toy['candidates']}**. Positional "
        f"verified: **{toy['verified']}**. T1 contains both pairs "
        "('repo rate' early, 'rate hike' later) but never the continuous "
        "phrase, so it is a false positive that positional verification "
        "rejects.")
if st.button("Find real examples in this collection"):
    with st.spinner("Mining 3-term phrases ..."):
        ss.mined = se.mine_false_positives(b, limit=10)
if ss.get("mined"):
    st.dataframe(pd.DataFrame(ss.mined), hide_index=True, width="stretch")

# --------------------------------------------------------------------------
# Search history
# --------------------------------------------------------------------------
section("Search history")
if ss.search_history:
    st.dataframe(pd.DataFrame(ss.search_history[:20]), hide_index=True,
                 width="stretch")
    again = st.selectbox("Rerun a previous query",
                         list(dict.fromkeys(h["Query"]
                                            for h in ss.search_history)))
    if st.button("Rerun"):
        _set_query(again)
        st.rerun()
else:
    st.caption("No searches yet.")
