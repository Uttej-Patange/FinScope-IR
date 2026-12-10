"""Page 3 - Text Preprocessing: configure and inspect every stage."""
import pandas as pd
import streamlit as st

from core import evaluation
from core.preprocessing import (HYPHEN_MODES, NORMALIZATIONS,
                                POSITION_CONVENTION, STOPWORD_SOURCE,
                                STOPWORDS, TOKEN_POLICY, config_label,
                                lemmatize, run_pipeline, stem)
from utils import charts, insights
from utils.components import inference_panel, page_header, pipeline, section
from utils.experiments import run_preprocessing
from utils.formatters import token_changes, token_diff, tokens_html
from utils.session_state import (LABELS_FILE, build_indexes, documents,
                                 index_status, log_activity)
from utils.validators import require_documents

EXAMPLE_WORDS = ["policies", "police", "digital", "digits", "accounting",
                 "accountability", "lending", "insured", "regulated",
                 "regulatory", "nominal", "nomination", "liquidity",
                 "liquidation", "banking", "studies", "running", "better"]

page_header("Preprocessing", "Explore and configure the text "
                             "transformations applied to documents and "
                             "queries.")
require_documents()
ss = st.session_state
docs = documents()
status = index_status()

# --------------------------------------------------------------------------
# Pipeline status
# --------------------------------------------------------------------------
cfg = ss.config
done = status == "ready"
state = "done" if done else "pending"


def _stage_state(enabled):
    return state if enabled else ("done" if done else "pending")


stages = [
    ("Raw Document", f"{len(docs)} documents with extracted text", "done"),
    ("Tokenization", "Letters/digits; hyphens kept for stage 5", state),
    ("Lowercasing", "On" if cfg["lowercase"] else "Off (skipped)",
     _stage_state(cfg["lowercase"])),
    ("Stopword Removal", ("NLTK list" if cfg["stopwords"] else "Off")
     + f"; min length {cfg['min_length']}", state),
    ("Hyphen Handling", cfg["hyphen"].capitalize(), state),
    ("Stemming / Lemmatization", NORMALIZATIONS[cfg["normalization"]],
     _stage_state(cfg["normalization"] != "none")),
    ("Inverted Index Creation",
     "Built and current" if done else
     ("Stale: rebuild needed" if status == "stale" else "Not built"),
     "done" if done else "current"),
]
pipeline(stages)

# --------------------------------------------------------------------------
# Controls
# --------------------------------------------------------------------------
section("Preprocessing configuration",
        "Applied identically to documents and queries. Changing it marks "
        "the indexes stale until they are rebuilt.")
with st.form("w_config_form"):
    c = st.columns(5)
    lowercase = c[0].checkbox("Lowercasing", cfg["lowercase"])
    stop = c[1].checkbox("Stopword removal", cfg["stopwords"])
    hyphen = c[2].selectbox("Hyphen handling", list(HYPHEN_MODES),
                            index=list(HYPHEN_MODES).index(cfg["hyphen"]),
                            format_func=lambda m: m.capitalize())
    norm = c[3].radio("Normalization", list(NORMALIZATIONS),
                      index=list(NORMALIZATIONS).index(
                          cfg["normalization"]),
                      format_func=NORMALIZATIONS.get)
    min_len = c[4].number_input("Minimum token length", 1, 5,
                                cfg["min_length"])
    st.selectbox("Language", ["English"], disabled=True,
                 help="Only English stop words, stemmer and lemmatizer are "
                      "implemented.")
    st.caption(" | ".join(HYPHEN_MODES.values()))
    b1, b2 = st.columns(2)
    apply = b1.form_submit_button("Apply configuration")
    apply_build = b2.form_submit_button("Apply and build indexes",
                                        type="primary")
if apply or apply_build:
    new = {"lowercase": lowercase, "stopwords": stop, "hyphen": hyphen,
           "normalization": norm, "min_length": int(min_len)}
    if new != ss.config:
        ss.config = new
        log_activity("Preprocessing configuration changed",
                     config_label(new))
    if apply_build:
        build_indexes()
    st.rerun()

st.caption(f"Active configuration: `{config_label(cfg)}`. Index: "
           f"**{status}**"
           + (f" (built {ss.bundle['built_at']} with "
              f"`{config_label(ss.bundle['config'])}`)" if ss.bundle
              else ""))

with st.expander("Tokenization policy and position convention"):
    st.markdown(TOKEN_POLICY)
    st.markdown(f"**Position convention.** {POSITION_CONVENTION}")
with st.expander(f"Stop-word list ({len(STOPWORDS)} words)"):
    st.caption(STOPWORD_SOURCE)
    st.code(", ".join(sorted(STOPWORDS)), language="text", wrap_lines=True)

# --------------------------------------------------------------------------
# Transformation display
# --------------------------------------------------------------------------
section("Transformation display")
mode = st.radio("Scope", ["Individual document", "Entire collection"],
                horizontal=True)

if mode == "Individual document":
    pick = st.columns([3, 1])
    names = {d["doc_id"]: f"{d['doc_id']} | {d['filename']}" for d in docs}
    doc_id = pick[0].selectbox("Document", list(names), format_func=names.get)
    chars = pick[1].number_input("Characters to process", 200, 20000, 1500,
                                 step=100)
    raw = next(d for d in docs if d["doc_id"] == doc_id)["raw_text"]
    sample = st.text_area("Sample text (editable)", raw[:chars], height=120)

    base = run_pipeline(sample, {**cfg, "normalization": "none"})
    stemmed = run_pipeline(sample, {**cfg, "normalization": "stem"})[-1]
    lemmas = run_pipeline(sample, {**cfg, "normalization": "lemma"})[-1]
    tok, low, stp, hyp = (s["tokens"] for s in base[:4])

    tabs = st.tabs(["Original text", "Tokenized", "Lowercased",
                    "Stopword-filtered", "Hyphen-normalized", "Stemmed",
                    "Lemmatized"])
    with tabs[0]:
        st.text(sample)
    with tabs[1]:
        st.caption(f"{len(tok)} tokens")
        st.markdown(f"<div class='token-box'>{tokens_html(tok)}</div>",
                    unsafe_allow_html=True)
    with tabs[2]:
        changed = sum(a != b for a, b in zip(tok, low))
        st.caption(f"{changed} of {len(tok)} tokens changed case"
                   + ("" if cfg["lowercase"] else " (lowercasing is off)"))
        st.markdown(f"<div class='token-box'>{token_changes(tok, low)}"
                    "</div>", unsafe_allow_html=True)
    with tabs[3]:
        removed = [t for t in low if t not in set(stp)]
        st.caption(f"Before: {len(low)} | removed: {len(low) - len(stp)} | "
                   f"remaining: {len(stp)} | examples removed: "
                   f"{', '.join(dict.fromkeys(removed[:12]))}")
        st.markdown(f"<div class='token-box'>{token_diff(low, stp)}</div>",
                    unsafe_allow_html=True)
    with tabs[4]:
        hyph = [t for t in stp if "-" in t]
        examples = [(t, " ".join(run_pipeline(t, {**cfg, "normalization":
                                                  "none"})[3]["tokens"]))
                    for t in dict.fromkeys(hyph)]
        st.caption(f"{len(hyph)} hyphenated tokens; mode "
                   f"'{cfg['hyphen']}'")
        if examples:
            st.dataframe(pd.DataFrame(examples[:15], columns=[
                "Original token", "After hyphen handling"]),
                hide_index=True)
        st.markdown(f"<div class='token-box'>{tokens_html(hyp)}</div>",
                    unsafe_allow_html=True)
    with tabs[5]:
        st.markdown(f"<div class='token-box'>"
                    f"{token_changes(hyp, stemmed['tokens'])}</div>",
                    unsafe_allow_html=True)
    with tabs[6]:
        st.markdown(f"<div class='token-box'>"
                    f"{token_changes(hyp, lemmas['tokens'])}</div>",
                    unsafe_allow_html=True)
    st.caption("Blue = token changed (hover to see the original); "
               "red strike-through = token removed.")

    rows = [{"Stage": s["stage"], "Enabled": s["enabled"],
             "Tokens": len(s["tokens"]),
             "Unique": len(set(s["tokens"])),
             "Time (ms)": round(s["seconds"] * 1000, 3)} for s in base[:4]]
    rows += [{"Stage": "Stemming (Porter)", "Enabled": True,
              "Tokens": len(stemmed["tokens"]),
              "Unique": len(set(stemmed["tokens"])),
              "Time (ms)": round(stemmed["seconds"] * 1000, 3)},
             {"Stage": "Lemmatization (WordNet)", "Enabled": True,
              "Tokens": len(lemmas["tokens"]),
              "Unique": len(set(lemmas["tokens"])),
              "Time (ms)": round(lemmas["seconds"] * 1000, 3)}]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
else:
    if status != "ready":
        st.info("Collection statistics are computed when the indexes are "
                "built. Use 'Apply and build indexes' above.")
    else:
        stats = pd.DataFrame(ss.bundle["stage_stats"])
        first = stats["Tokens"].iloc[0]
        stats["Tokens removed (%)"] = (
            (1 - stats["Tokens"] / first) * 100).round(1)
        st.dataframe(stats, hide_index=True, width="stretch")
        st.plotly_chart(charts.bar(stats, "Stage", "Unique terms",
                                   "Vocabulary size after each stage",
                                   "Pipeline stage", "Unique terms"),
                        width="stretch")
        st.caption("Counts cover the whole collection under the active "
                   "configuration. Times are summed over all documents.")

# --------------------------------------------------------------------------
# Stemming versus lemmatization
# --------------------------------------------------------------------------
section("Stemming versus lemmatization")
left, right = st.columns(2)
with left:
    with st.container(border=True):
        st.markdown("**Porter stemming**: suffix-stripping rules; fast; can "
                    "produce non-dictionary stems and merge unrelated "
                    "words.")
with right:
    with st.container(border=True):
        st.markdown("**WordNet lemmatization**: dictionary base forms; "
                    "keeps meaning; here uses the default noun part of "
                    "speech, so verb forms are often unchanged.")
st.dataframe(pd.DataFrame([{"Word": w, "Porter stem": stem(w),
                            "WordNet lemma": lemmatize(w)}
                           for w in EXAMPLE_WORDS]),
             hide_index=True, width="stretch")

labels = evaluation.load_labels(LABELS_FILE)
with st.expander("Evaluation protocol, query set and relevance labels"):
    st.markdown(
        f"Same corpus, query set, relevance labels and retrieval model for "
        f"every configuration; each row changes one stage. Retrieval model: "
        f"TF-IDF ranked over the union of postings; cut-off K = "
        f"{evaluation.K}. Precision@K = relevant in top K / K; Recall@K = "
        f"relevant in top K / all relevant; F1 = harmonic mean; MAP = mean "
        f"average precision. Queries with no relevant documents are "
        f"excluded from the means.\n\n{evaluation.LABEL_METHOD}")
    st.dataframe(pd.DataFrame([{"ID": q["id"], "Query": q["query"],
                                "Type": q["type"],
                                "Relevant documents": len(q["relevant"]),
                                "Notes": q["notes"]} for q in labels]),
                 hide_index=True, width="stretch")

exp = ss.experiments.get("preprocessing")
if st.button("Run comparison experiment" if not exp
             else "Re-run comparison experiment", type="primary"):
    run_preprocessing()
    st.rerun()

if exp:
    summary = pd.DataFrame(exp["summary"])
    st.caption(f"Experiment run {exp['timestamp']} on "
               f"{exp['corpus']['documents']} documents.")
    st.dataframe(summary.style.format(
        {c: "{:.3f}" for c in ["P@10", "R@10", "F1@10", "MAP"]}),
        hide_index=True, width="stretch")
    st.plotly_chart(charts.grouped_bar(
        summary, "Configuration", ["P@10", "R@10", "F1@10", "MAP"],
        "Retrieval quality per configuration (mean over evaluated queries)",
        "Configuration", "Score (0-1)"), width="stretch")
    section("Inference")
    inference_panel(*insights.preprocessing(exp["summary"]))
else:
    st.info("Run the comparison experiment to get measured vocabulary "
            "sizes, processing times and retrieval metrics.")
