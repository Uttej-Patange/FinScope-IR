"""Page 7 - Experiments & Insights: measured evidence and inferences."""
import json
import statistics

import pandas as pd
import streamlit as st

from core import evaluation
from utils import charts, insights
from utils.components import inference_panel, page_header, section
from utils.experiments import run_phrase, run_preprocessing
from utils.session_state import LABELS_FILE, documents, index_status
from utils.validators import empty_state, require_documents

DICT_PAGE = "pages/06_Dictionary_Tolerant.py"
METRICS = ["P@10", "R@10", "F1@10", "MAP"]

LIMITATIONS = [
    "Bundled documents are pre-extracted text; original file sizes and "
    "page images are not available, and scanned PDFs yield no text (no "
    "OCR).",
    "English-only preprocessing: Hindi headers in some RBI circulars are "
    "not tokenized.",
    "The NLTK stop-word list is generic, not tuned to banking language.",
    "Porter stemming over-normalizes some domain terms (e.g. 'digital' -> "
    "'digit'); the WordNet lemmatizer uses the noun part of speech only.",
    "TF-IDF has no document-length normalization, so long annual reports "
    "can dominate rankings; there is no semantic understanding of intent.",
    "The document-level biword index cannot verify phrases of three or "
    "more terms without positional information.",
    "The BST is unbalanced and sensitive to insertion order; timings come "
    "from pure-Python implementations.",
    "Spelling correction ignores context and ranks ties by document "
    "frequency; Soundex assumes English pronunciation.",
    "Indexes live in Streamlit session memory: they are rebuilt per "
    "session and are not persisted across restarts.",
    "Only 15 labelled queries (one with no relevant documents) drafted by "
    "the assistant and verified by the student.",
]
IMPLEMENTED = [
    "Configurable preprocessing with consistent query processing",
    "Inverted, biword and positional indexes with stale-index detection",
    "TF-IDF ranking and Boolean retrieval with a full query trace",
    "Genuine BST and B-Tree with search paths and repeated timings",
    "Edit distance, k-gram, wildcard and Soundex correction connected to "
    "search",
]
FUTURE = [
    "OCR for scanned PDFs and multilingual (Hindi) preprocessing",
    "BM25 or length-normalized ranking and query expansion with banking "
    "synonyms (e.g. NPA = non performing assets)",
    "Semantic embeddings and hybrid lexical + vector retrieval",
    "POS-aware lemmatization and a domain stop-word list",
    "Context-aware spelling correction trained on the domain vocabulary",
    "Larger, independently labelled evaluation set",
    "Persistent, incremental index storage for large collections",
]

page_header("Experiments & Insights", "Review measured experiments, charts "
                                      "and the compulsory inferences.")
require_documents()
ss = st.session_state
ex = ss.experiments
ready = index_status() == "ready"

# --------------------------------------------------------------------------
# Summary
# --------------------------------------------------------------------------
pre, phr = ex.get("preprocessing"), ex.get("phrase")
dic, tol = ex.get("dictionary"), ex.get("tolerant")
latency = [h["Latency (ms)"] for h in ss.search_history]
labels = evaluation.load_labels(LABELS_FILE)
m = st.columns(4)
m[0].metric("Experiments executed", len(ex))
m[1].metric("Queries tested",
            len(ss.search_history) + (len(labels) if pre else 0)
            + (len(phr["summary"]) if phr else 0)
            + (dic["params"]["queries"] if dic else 0)
            + (tol["params"]["pairs"] if tol else 0))
m[2].metric("Documents", len(documents()))
m[3].metric("Median search latency",
            f"{statistics.median(latency):.2f} ms" if latency else "none")
m = st.columns(3)
if pre:
    best = max(pre["summary"], key=lambda r: r["MAP"])
    m[0].metric("Best preprocessing (by MAP)", best["Configuration"],
                help=f"MAP {best['MAP']:.3f}")
if dic:
    ok = [r for r in dic["summary"] if r["Found"] == "Yes"]
    if ok:
        b_med = statistics.median(r["BST lookup median (us)"] for r in ok)
        t_med = statistics.median(r["B-Tree lookup median (us)"] for r in ok)
        m[1].metric("Faster dictionary (median successful lookup)",
                    "B-Tree" if t_med < b_med else "BST",
                    help=f"BST {b_med:.2f} us, B-Tree {t_med:.2f} us")
if tol:
    best_t = max(tol["summary"], key=lambda r: r["Correction success rate"])
    m[2].metric("Tolerant correction success rate",
                f"{best_t['Correction success rate']:.0%}",
                help=best_t["Method"])


def run_button(label, func, needs_index=True):
    if needs_index and not ready:
        st.caption("Build or rebuild the indexes to run this experiment.")
        return
    if st.button(label):
        func()
        st.rerun()


# --------------------------------------------------------------------------
# Experiments
# --------------------------------------------------------------------------
section("Experiment 1: Preprocessing")
if pre:
    df = pd.DataFrame(pre["summary"])
    st.dataframe(df.style.format({c: "{:.3f}" for c in METRICS}),
                 hide_index=True, width="stretch")
    c1, c2 = st.columns(2)
    c1.plotly_chart(charts.bar(df, "Configuration", "Vocabulary size",
                               "Vocabulary size per configuration",
                               "Configuration", "Unique terms"),
                    width="stretch")
    c2.plotly_chart(charts.grouped_bar(df, "Configuration", METRICS,
                                       "Retrieval quality",
                                       "Configuration", "Score (0-1)"),
                    width="stretch")
    st.caption(f"{pre['params']['queries']} labelled queries, TF-IDF "
               f"ranking, K = {pre['params']['k']}; run {pre['timestamp']}.")
else:
    empty_state("Not run yet", "Runs six full preprocessing passes (about "
                "1-2 minutes).")
run_button("Run preprocessing experiment", run_preprocessing, False)

section("Experiment 2: Phrase retrieval")
if phr:
    df = pd.DataFrame(phr["summary"])
    st.dataframe(df, hide_index=True, width="stretch")
    st.plotly_chart(charts.grouped_bar(
        df, "Phrase", ["Biword candidates", "Positional verified"],
        "Biword candidates vs positional verified matches", "Phrase",
        "Documents", names=["Biword", "Positional"]), width="stretch")
    st.caption(f"{phr['params']['documents']} documents, "
               f"{phr['params']['repetitions']} repetitions, median time.")
else:
    empty_state("Not run yet", "Runs the 12 banking phrases through both "
                "indexes.")
run_button("Run phrase experiment", run_phrase)

section("Experiment 3: Dictionary performance")
if dic:
    df = pd.DataFrame(dic["summary"])
    cols = ["Query", "Found", "BST lookup median (us)",
            "B-Tree lookup median (us)", "BST comparisons",
            "B-Tree comparisons"]
    st.dataframe(df[cols].head(25).round(3), hide_index=True,
                 width="stretch")
    p = dic["params"]
    st.caption(f"{p['queries']} lookups, B-Tree t = {p['t']}, BST "
               f"unbalanced ({p['order']} insertion, height "
               f"{p['bst_height']}), B-Tree height {p['btree_height']}, "
               f"construction BST {p['bst_build_ms']:.0f} ms / B-Tree "
               f"{p['btree_build_ms']:.0f} ms.")
else:
    empty_state("Not run yet", "Build the trees and run the benchmark.",
                "Open Dictionary & Tolerant Retrieval", DICT_PAGE)

section("Experiment 4: Tolerant retrieval")
if tol:
    st.dataframe(pd.DataFrame(tol["summary"]).style.format({
        "Correction success rate": "{:.1%}",
        "Retrieval success after correction": "{:.1%}",
        "Avg correction time (ms)": "{:.3f}"}), hide_index=True,
        width="stretch")
else:
    empty_state("Not run yet", "Run the evaluation on the Tolerant "
                "Retrieval tab.", "Open Dictionary & Tolerant Retrieval",
                DICT_PAGE)

# --------------------------------------------------------------------------
# Compulsory inference and discussion
# --------------------------------------------------------------------------
section("Compulsory inference and discussion")


def missing(what):
    st.info(f"Run {what} first; the inference is generated from its "
            "measurements.")


with st.expander("Q1. Which preprocessing technique improved retrieval "
                 "quality?"):
    if pre:
        df = pd.DataFrame(pre["summary"])
        st.dataframe(df[["Configuration"] + METRICS].round(3),
                     hide_index=True, width="stretch")
        st.caption(evaluation.LABEL_METHOD)
        interp, _, limits = insights.preprocessing(pre["summary"])
        steps = df.set_index("Configuration")["MAP"]
        gains = steps.diff().dropna()
        best_step = gains.idxmax()
        inference_panel(interp, f"'{best_step}' gave the largest MAP gain "
                        f"(+{gains.max():.3f}) over the previous row.",
                        limits)
    else:
        missing("Experiment 1")

with st.expander("Q2. Was stemming or lemmatization better for this "
                 "dataset?"):
    if pre:
        df = pd.DataFrame(pre["summary"])
        sl = df[df["Configuration"].isin(["+ Stemming", "+ Lemmatization"])]
        st.dataframe(sl[["Configuration", "Vocabulary size",
                         "Processing time (s)"] + METRICS].round(3),
                     hide_index=True, width="stretch")
        detail = pd.DataFrame(pre["detail"])
        pivot = detail[detail["Configuration"].isin(
            ["+ Stemming", "+ Lemmatization"])].pivot(
            index="Query", columns="Configuration", values="AP")
        st.caption("Average precision per query")
        st.dataframe(pivot.round(3), width="stretch")
        inference_panel(*insights.preprocessing(pre["summary"]))
    else:
        missing("Experiment 1")

with st.expander("Q3. Which phrase query index was more accurate?"):
    if phr:
        df = pd.DataFrame(phr["summary"])
        st.dataframe(df[["Phrase", "Length", "Biword candidates",
                         "Positional verified", "False positives",
                         "Biword median (ms)", "Positional median (ms)"]],
                     hide_index=True, width="stretch")
        inference_panel(*insights.phrase(phr["summary"]))
    else:
        missing("Experiment 2")

with st.expander("Q4. Which tree structure was faster?"):
    if dic:
        df = pd.DataFrame(dic["summary"])
        agg = df.groupby("Found")[["BST lookup median (us)",
                                   "B-Tree lookup median (us)",
                                   "BST comparisons",
                                   "B-Tree comparisons"]].median()
        st.dataframe(agg.round(3), width="stretch")
        inference_panel(*insights.dictionary(dic["params"], dic["summary"]))
    else:
        missing("Experiment 3")

with st.expander("Q5. How tolerant was the retrieval model?"):
    if tol:
        st.dataframe(pd.DataFrame(tol["detail"]).head(30),
                     hide_index=True, width="stretch")
        inference_panel(*insights.tolerant(tol["summary"],
                                           tol["params"]["skipped"]))
    else:
        missing("Experiment 4")

with st.expander("Q6. What are the limitations of the system?"):
    st.markdown("\n".join(f"- {item}" for item in LIMITATIONS))

with st.expander("Q7. How can the system be improved?"):
    st.markdown("**Already implemented in this system**")
    st.markdown("\n".join(f"- {item}" for item in IMPLEMENTED))
    st.markdown("**Proposed future work (not implemented)**")
    st.markdown("\n".join(f"- {item}" for item in FUTURE))

# --------------------------------------------------------------------------
# Export
# --------------------------------------------------------------------------
section("Export")


def md_table(df):
    def cell(v):
        return f"{v:.4g}" if isinstance(v, float) else str(v)
    rows = [" | ".join(df.columns),
            " | ".join("---" for _ in df.columns)]
    rows += [" | ".join(cell(v) for v in r)
             for r in df.itertuples(index=False)]
    return "\n".join(rows)


def report():
    lines = ["# Experimental report", "",
             f"Documents: {len(documents())}", ""]
    if ss.bundle:
        lines += [f"Index configuration: {ss.bundle['config']}",
                  f"Index built: {ss.bundle['built_at']}", ""]
    titles = {"preprocessing": "Q1/Q2 Preprocessing",
              "phrase": "Q3 Phrase retrieval",
              "dictionary": "Q4 Dictionary performance",
              "tolerant": "Q5 Tolerant retrieval"}
    generators = {
        "preprocessing": lambda e: insights.preprocessing(e["summary"]),
        "phrase": lambda e: insights.phrase(e["summary"]),
        "dictionary": lambda e: insights.dictionary(e["params"],
                                                    e["summary"]),
        "tolerant": lambda e: insights.tolerant(e["summary"],
                                                e["params"]["skipped"]),
    }
    for key, title in titles.items():
        e = ex.get(key)
        if not e:
            continue
        table = pd.DataFrame(e["summary"]).head(30)
        interp, inf, lim = generators[key](e)
        lines += [f"## {title}", "", f"Run: {e['timestamp']}",
                  f"Parameters: {json.dumps(e['params'], default=str)}", "",
                  md_table(table), "",
                  f"Interpretation: {interp}", "", f"Inference: {inf}", "",
                  f"Limitations: {lim}", ""]
    lines += ["## Q6 Limitations", ""] + [f"- {x}" for x in LIMITATIONS]
    lines += ["", "## Q7 Improvements", ""] + [f"- {x}" for x in FUTURE]
    return "\n".join(lines)


c = st.columns(4)
for i, key in enumerate(["preprocessing", "phrase", "dictionary",
                         "tolerant"]):
    if key in ex:
        c[i].download_button(
            f"{key.capitalize()} results (CSV)",
            pd.DataFrame(ex[key]["summary"]).to_csv(index=False),
            f"{key}_results.csv", "text/csv")
c = st.columns(3)
c[0].download_button(
    "Experiment configuration (JSON)",
    json.dumps({k: {f: v for f, v in e.items() if f != "detail"}
                for k, e in ex.items()}, indent=2, default=str),
    "experiments.json", "application/json", disabled=not ex)
if ss.bundle:
    stats = pd.DataFrame(ss.bundle["stage_stats"])
    c[1].download_button("Index statistics (CSV)",
                         stats.to_csv(index=False), "index_statistics.csv",
                         "text/csv")
c[2].download_button("Experimental report (Markdown)", report(),
                     "experimental_report.md", "text/markdown",
                     disabled=not ex)
