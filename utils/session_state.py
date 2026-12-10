"""Session-state initialisation and management (spec 12.4).

Everything lives in st.session_state, which is scoped to one browser
session: it survives page changes but not an app restart.

Naming rule: widgets and forms share this namespace with app state, so
every widget/form key starts with WIDGET_PREFIX ("w_") and no app-state
key does. tests/test_session_keys.py enforces the rule.
"""
import hashlib
import time
from datetime import datetime
from pathlib import Path

import streamlit as st

from core import (biword_index, inverted_index, positional_index,
                  tolerant_retrieval)
from core.document_loader import load_bundled
from core.preprocessing import DEFAULT_CONFIG, process_corpus
from utils.logging_config import get_logger

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "documents.json"
LABELS_FILE = ROOT / "data" / "relevance_labels.csv"
COLLECTION_NAME = "Banking & Financial Documents"
WIDGET_PREFIX = "w_"
log = get_logger(__name__)


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def init():
    ss = st.session_state
    if "initialised" in ss:
        return
    ss.initialised = True
    ss.documents = []
    ss.corpus_version = 0
    ss.config = dict(DEFAULT_CONFIG)
    ss.bundle = None            # built indexes
    ss.trees = None             # BST / B-Tree
    ss.tolerant = None          # k-gram / Soundex structures
    ss.activity = []
    ss.search_history = []
    ss.experiments = {}
    load_bundled_collection()


def log_activity(activity, details, status="Success"):
    st.session_state.activity.insert(
        0, {"Timestamp": now(), "Activity": activity, "Details": details,
            "Status": status})
    log.info("%s | %s | %s", activity, details, status)


def documents(ready_only=True):
    docs = st.session_state.documents
    if ready_only:
        return [d for d in docs if d["extraction_status"] != "failed"]
    return docs


def corpus_changed(activity, details):
    st.session_state.corpus_version += 1
    log_activity(activity, details)


def load_bundled_collection():
    if not DATA_FILE.exists():
        log_activity("Load bundled collection", "data/documents.json missing",
                     "Error")
        return
    st.session_state.documents = load_bundled(DATA_FILE)
    corpus_changed("Bundled collection loaded",
                   f"{len(st.session_state.documents)} documents")


def next_doc_id():
    used = {d["doc_id"] for d in st.session_state.documents}
    n = len(used) + 1
    while f"D{n:04d}" in used:
        n += 1
    return f"D{n:04d}"


def fingerprint():
    docs = documents()
    raw = "|".join(f"{d['doc_id']}:{len(d['raw_text'])}" for d in docs)
    return hashlib.sha1(raw.encode()).hexdigest()[:10]


# --------------------------------------------------------------------------
# Index state
# --------------------------------------------------------------------------
def index_status():
    """One of: none, stale, ready."""
    bundle = st.session_state.bundle
    if bundle is None:
        return "none"
    if (bundle["config"] != st.session_state.config
            or bundle["corpus_version"] != st.session_state.corpus_version):
        return "stale"
    return "ready"


def system_status():
    docs = st.session_state.documents
    if not docs:
        return "No dataset", "neutral"
    if any(d["extraction_status"] == "failed" for d in docs):
        warn = True
    else:
        warn = False
    status = index_status()
    if status == "ready":
        return ("Index ready (some files failed)" if warn
                else "Index ready"), ("warning" if warn else "success")
    if status == "stale":
        return "Index stale: rebuild needed", "warning"
    return "Documents loaded", "info"


def build_indexes():
    """Preprocess the collection and build all three indexes."""
    docs = documents()
    config = dict(st.session_state.config)
    with st.status("Building indexes ...", expanded=True) as status:
        bar = st.progress(0.0, text="Preprocessing documents")
        start = time.perf_counter()
        doc_tokens, surface_df, stage_stats = process_corpus(
            docs, config,
            lambda f, d: bar.progress(f, text=f"Preprocessing {d}"))
        t_pre = time.perf_counter() - start
        timings = {"Preprocessing": t_pre}
        built = {}
        for name, module in (("inverted", inverted_index),
                             ("biword", biword_index),
                             ("positional", positional_index)):
            status.update(label=f"Building {name} index ...")
            start = time.perf_counter()
            built[name] = module.build(doc_tokens)
            timings[f"{name.capitalize()} index"] = (time.perf_counter()
                                                     - start)
        st.session_state.bundle = {
            **built, "doc_tokens": doc_tokens, "surface_df": surface_df,
            "N": len(doc_tokens), "stage_stats": stage_stats,
            "timings_s": timings, "config": config,
            "corpus_version": st.session_state.corpus_version,
            "fingerprint": fingerprint(), "built_at": now(),
        }
        st.session_state.trees = None
        st.session_state.tolerant = None
        status.update(label="Indexes ready", state="complete",
                      expanded=False)
    log_activity("Indexes built",
                 f"{len(docs)} documents, {len(built['inverted']):,} terms, "
                 f"{sum(timings.values()):.1f} s")


def tolerant_structures(k=3):
    """k-gram / Soundex structures for the current index (cached)."""
    tol = st.session_state.tolerant
    bundle = st.session_state.bundle
    if tol is None or tol["k"] != k or tol["built_at"] != bundle["built_at"]:
        tol = tolerant_retrieval.build(bundle["surface_df"], k)
        tol["built_at"] = bundle["built_at"]
        st.session_state.tolerant = tol
    return tol


# --------------------------------------------------------------------------
# Experiments and history
# --------------------------------------------------------------------------
def record_experiment(key, name, params, summary, detail=None):
    """Store an experiment; an empty result is refused, never recorded.

    Every page reads experiments only from here, so no page can receive a
    result without rows. Returns True when the experiment was recorded.
    """
    if not summary:
        st.warning(f"{name}: the run produced no results, so nothing was "
                   "recorded. The previous result, if any, is kept.")
        log_activity(f"Experiment: {name}", "no results; not recorded",
                     "Warning")
        return False
    bundle = st.session_state.bundle
    st.session_state.experiments[key] = {
        "id": f"{key}-{len(st.session_state.experiments) + 1}",
        "name": name, "timestamp": now(),
        "corpus": {"documents": len(documents()),
                   "fingerprint": fingerprint()},
        "index_config": bundle["config"] if bundle else None,
        "index_built_at": bundle["built_at"] if bundle else None,
        "params": params, "summary": summary, "detail": detail or [],
    }
    log_activity(f"Experiment: {name}", f"{len(summary)} result rows")
    return True


def add_search_history(query, method, count, latency_ms, corrected=False):
    st.session_state.search_history.insert(0, {
        "Timestamp": now(), "Query": query, "Method": method,
        "Results": count, "Latency (ms)": round(latency_ms, 3),
        "Tolerant correction": "Yes" if corrected else "No"})


def reset_workspace():
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.session_state.initialised = True
    st.session_state.documents = []
    st.session_state.corpus_version = 0
    st.session_state.config = dict(DEFAULT_CONFIG)
    st.session_state.bundle = None
    st.session_state.trees = None
    st.session_state.tolerant = None
    st.session_state.activity = []
    st.session_state.search_history = []
    st.session_state.experiments = {}
    log_activity("Workspace reset", "Collection and derived data removed")
