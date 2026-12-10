"""Page 4 - Index Explorer: the actual inverted, biword, positional data."""
import sys

import pandas as pd
import streamlit as st

from core import biword_index, inverted_index, positional_index
from core.preprocessing import POSITION_CONVENTION, config_label, preprocess
from utils.components import page_header, section
from utils.session_state import build_indexes
from utils.validators import require_indexes

PAGE_SIZE = 50

page_header("Index Explorer", "Inspect the inverted, biword and positional "
                              "indexes built from the preprocessed "
                              "collection.")
require_indexes()
ss = st.session_state
b = ss.bundle
names = {d["doc_id"]: d["filename"] for d in ss.documents}
st.caption(f"Built {b['built_at']} from {b['N']} documents with "
           f"`{config_label(b['config'])}`.")
if st.button("Rebuild indexes"):
    build_indexes()
    st.rerun()


def paginate(rows, key):
    pages = max(1, -(-len(rows) // PAGE_SIZE))
    page = st.number_input(f"Page (1-{pages}, {PAGE_SIZE} rows each)", 1,
                           pages, 1, key=key)
    return rows[(page - 1) * PAGE_SIZE: page * PAGE_SIZE]


def postings_text(doc_ids, limit=20):
    ids = sorted(doc_ids)
    more = f" ... (+{len(ids) - limit})" if len(ids) > limit else ""
    return ", ".join(ids[:limit]) + more


t_inv, t_bi, t_pos, t_stats = st.tabs(["Inverted Index", "Biword Index",
                                       "Positional Index",
                                       "Index Statistics"])

with t_inv:
    st.markdown("`term -> posting list of document IDs` (with term "
                "frequency per document)")
    c = st.columns([2, 1, 1])
    query = c[0].text_input("Search vocabulary", "",
                            placeholder="e.g. loan, kyc, deposit")
    match = c[1].selectbox("Match", ["Prefix", "Contains"])
    order = c[2].selectbox("Sort by", ["Document frequency", "Term"])
    q = query.strip().lower()
    terms = [t for t in b["inverted"]
             if not q or (t.startswith(q) if match == "Prefix" else q in t)]
    if order == "Term":
        terms.sort()
    else:
        terms.sort(key=lambda t: (-len(b["inverted"][t]), t))
    st.caption(f"{len(terms):,} matching terms")
    shown = paginate(terms, "w_inv_page")
    st.dataframe(pd.DataFrame([{
        "Term": t, "Document frequency": len(b["inverted"][t]),
        "Collection frequency": sum(b["inverted"][t].values()),
        "Posting list": postings_text(b["inverted"][t])} for t in shown]),
        hide_index=True, width="stretch")
    if shown:
        term = st.selectbox("Inspect term", shown)
        post = b["inverted"][term]
        st.markdown(f"**{term}**: document frequency {len(post)}, "
                    f"collection frequency {sum(post.values()):,}")
        st.dataframe(pd.DataFrame([{
            "Document ID": d, "Document": names.get(d, d),
            "Term frequency": tf,
            "Positions (first 15)": ", ".join(
                map(str, b["positional"][term][d][:15]))}
            for d, tf in sorted(post.items(), key=lambda x: -x[1])]),
            hide_index=True, width="stretch")

with t_bi:
    st.markdown("`(term_i, term_i+1) -> posting list of documents`")
    text = st.text_input("Search for a biword (2 or more words)",
                         "capital adequacy")
    terms = preprocess(text, b["config"])
    if len(terms) >= 2:
        rows = []
        for pair in zip(terms, terms[1:]):
            post = b["biword"].get(pair, set())
            rows.append({"Biword": " ".join(pair),
                         "Document frequency": len(post),
                         "Posting list": postings_text(post)})
        st.caption(f"Query processed to `{' '.join(terms)}`")
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        first = b["biword"].get(tuple(terms[:2]), set())
        if first:
            doc = st.selectbox("Source context for the first biword",
                               sorted(first))
            toks = b["doc_tokens"][doc]
            starts = b["positional"][terms[0]][doc]
            hits = [p for p in starts
                    if p + 1 < len(toks) and toks[p + 1] == terms[1]][:3]
            for p in hits:
                st.markdown(f"... {' '.join(toks[max(0, p - 6):p])} "
                            f"**{' '.join(toks[p:p + 2])}** "
                            f"{' '.join(toks[p + 2:p + 8])} ...")
    else:
        st.info("Enter at least two terms that survive preprocessing.")
    st.caption("Most frequent biwords")
    top = sorted(b["biword"].items(), key=lambda kv: -len(kv[1]))
    shown = paginate(top, "w_bi_page")
    st.dataframe(pd.DataFrame([{"Biword": " ".join(p),
                                "Document frequency": len(d),
                                "Posting list": postings_text(d)}
                               for p, d in shown]),
                 hide_index=True, width="stretch")

with t_pos:
    st.markdown("`term -> document ID -> positions`")
    st.caption(POSITION_CONVENTION)
    text = st.text_input("Terms to inspect", "repo rate")
    for term in dict.fromkeys(preprocess(text, b["config"])):
        plist = b["positional"].get(term, {})
        st.markdown(f"**{term}**: {len(plist)} documents, "
                    f"{sum(len(v) for v in plist.values()):,} positions")
        st.dataframe(pd.DataFrame([{
            "Term": term, "Document ID": d, "Document": names.get(d, d),
            "Term frequency": len(p),
            "Positions": ", ".join(map(str, p[:30]))
            + (" ..." if len(p) > 30 else "")}
            for d, p in sorted(plist.items(), key=lambda x: -len(x[1]))]),
            hide_index=True, width="stretch")


def deep_size(obj):
    """Upper-bound bytes of nested containers and their contents."""
    stack, total = [obj], 0
    while stack:
        item = stack.pop()
        total += sys.getsizeof(item)
        if isinstance(item, dict):
            stack.extend(item.keys())
            stack.extend(item.values())
        elif isinstance(item, (list, tuple, set, frozenset)):
            stack.extend(item)
    return total


with t_stats:
    inv = inverted_index.stats(b["inverted"])
    bi = biword_index.stats(b["biword"])
    pos = positional_index.stats(b["positional"])
    m = st.columns(4)
    m[0].metric("Vocabulary size", f"{inv['Vocabulary size']:,}")
    m[1].metric("Posting entries", f"{inv['Posting entries']:,}")
    m[2].metric("Biword entries", f"{bi['Biword entries']:,}")
    m[3].metric("Positional postings", f"{pos['Stored positions']:,}")
    st.dataframe(pd.DataFrame([
        {"Index": "Inverted", "Dictionary entries": inv["Vocabulary size"],
         "Postings": inv["Posting entries"],
         "Build time (s)": round(b["timings_s"]["Inverted index"], 3)},
        {"Index": "Biword", "Dictionary entries": bi["Biword entries"],
         "Postings": bi["Biword postings"],
         "Build time (s)": round(b["timings_s"]["Biword index"], 3)},
        {"Index": "Positional",
         "Dictionary entries": inv["Vocabulary size"],
         "Postings": pos["Stored positions"],
         "Build time (s)": round(b["timings_s"]["Positional index"], 3)},
    ]), hide_index=True, width="stretch")
    st.caption(f"Documents represented: {b['N']} | preprocessing time "
               f"{b['timings_s']['Preprocessing']:.2f} s | generated "
               f"{b['built_at']} | corpus fingerprint {b['fingerprint']}. "
               "Positional postings count stored positions (one per "
               "token).")
    section("Approximate in-memory size")
    st.caption("Measured the same way for all three indexes: Python object "
               "sizes (sys.getsizeof) summed over every container, key and "
               "value. Shared strings and small integers are counted at "
               "every reference, so this is an upper bound, not a "
               "serialized file size. Takes several seconds.")
    if st.button("Measure memory"):
        with st.spinner("Measuring ..."):
            ss.index_memory = {
                name: deep_size(b[name]) / 1e6
                for name in ("inverted", "biword", "positional")}
    if ss.get("index_memory"):
        st.dataframe(pd.DataFrame([{"Index": k.capitalize(),
                                    "Approx. memory (MB)": round(v, 1)}
                                   for k, v in ss.index_memory.items()]),
                     hide_index=True)
