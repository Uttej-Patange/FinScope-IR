"""Page 1 - Overview dashboard: live state of corpus, indexes, activity."""
import statistics
from collections import Counter

import pandas as pd
import streamlit as st

from utils import charts
from utils.components import page_header, section
from utils.session_state import build_indexes, documents, index_status
from utils.validators import empty_state

page_header("Overview", "Monitor your document collection and retrieval "
                        "system.")
ss = st.session_state
all_docs, docs = ss.documents, documents()
bundle = ss.bundle if index_status() == "ready" else None

top = st.columns([4, 1])
top[0].caption(f"Last successful indexing: "
               f"{ss.bundle['built_at'] if ss.bundle else 'not yet built'}")
if top[1].button("Refresh Statistics", width="stretch"):
    st.rerun()

latencies = [h["Latency (ms)"] for h in ss.search_history]
k = st.columns(4)
k[0].metric("Total Documents", len(docs),
            help="Documents successfully extracted (ready or warning).")
k[1].metric("Unique Terms",
            f"{len(bundle['inverted']):,}" if bundle else "not built",
            help="Vocabulary size of the inverted index for the active "
                 "preprocessing configuration.")
k[2].metric("Indexes Created", 3 if bundle else 0,
            help="Inverted, biword and positional indexes that are built "
                 "and up to date.")
k[3].metric("Median Search Time",
            f"{statistics.median(latencies):.2f} ms" if latencies
            else "no searches",
            help="Median end-to-end latency of searches run in this "
                 "session.")

if not all_docs:
    empty_state("No documents loaded", "Upload a collection or load the "
                "bundled one to see statistics.", "Open Document Library",
                "pages/02_Document_Library.py")
    st.stop()

left, right = st.columns(2)
with left:
    with st.container(border=True):
        formats = Counter(d["file_type"] for d in all_docs)
        st.plotly_chart(charts.doughnut(list(formats), list(formats.values()),
                                        "Document type distribution"),
                        width="stretch")
with right:
    with st.container(border=True):
        words = [d["word_count"] for d in docs] or [0]
        failed = sum(d["extraction_status"] == "failed" for d in all_docs)
        stats = [
            ("Total words (raw text)", f"{sum(words):,}"),
            ("Tokens indexed",
             f"{sum(len(t) for t in bundle['doc_tokens'].values()):,}"
             if bundle else "build indexes first"),
            ("Unique terms",
             f"{len(bundle['inverted']):,}" if bundle
             else "build indexes first"),
            ("Average document length", f"{statistics.mean(words):,.0f} "
                                        "words"),
            ("Minimum document length", f"{min(words):,} words"),
            ("Maximum document length", f"{max(words):,} words"),
            ("Documents successfully extracted", f"{len(docs)}"),
            ("Documents with extraction errors", f"{failed}"),
        ]
        st.markdown("**Collection statistics**")
        st.dataframe(pd.DataFrame(stats, columns=["Statistic", "Value"]),
                     hide_index=True, width="stretch")

section("Quick actions")
q = st.columns(5)
q[0].page_link("pages/02_Document_Library.py", label="Upload documents",
               icon=":material/upload:")
q[1].page_link("pages/03_Preprocessing.py", label="Run preprocessing",
               icon=":material/filter_alt:")
if q[2].button("Build indexes", disabled=index_status() == "ready"):
    build_indexes()
    st.rerun()
q[3].page_link("pages/05_Search_Workbench.py", label="Open Search Workbench",
               icon=":material/search:")
q[4].page_link("pages/07_Experiments.py", label="View experiments",
               icon=":material/insights:")

section("Recent activity")
if ss.activity:
    st.dataframe(pd.DataFrame(ss.activity[:15]), hide_index=True,
                 width="stretch")
else:
    st.caption("No activity yet.")
