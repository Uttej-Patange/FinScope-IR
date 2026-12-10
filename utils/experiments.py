"""Experiment runners shared by several pages; results are recorded with
their configuration for reproducibility (spec 12.7)."""
import streamlit as st

from core import evaluation
from core.benchmark import phrase_experiment
from core.search_engine import DEFAULT_PHRASES
from utils.session_state import LABELS_FILE, documents, record_experiment

PHRASE_REPEATS = 20


def run_preprocessing():
    labels = evaluation.load_labels(LABELS_FILE)
    bar = st.progress(0.0, text="Starting")
    summary, detail = evaluation.run_preprocessing_experiment(
        documents(), labels, lambda f, name: bar.progress(f, text=name))
    record_experiment(
        "preprocessing", "Preprocessing and normalization",
        {"configs": [c for c, _ in evaluation.EXPERIMENT_CONFIGS],
         "queries": len(labels), "k": evaluation.K,
         "model": "TF-IDF ranked over the union of postings",
         "labels": evaluation.LABEL_METHOD}, summary, detail)


def run_phrase():
    bundle = st.session_state.bundle
    rows = phrase_experiment(bundle, DEFAULT_PHRASES, bundle["config"],
                             PHRASE_REPEATS)
    record_experiment("phrase", "Phrase retrieval: biword vs positional",
                      {"phrases": DEFAULT_PHRASES,
                       "repetitions": PHRASE_REPEATS,
                       "timer": "perf_counter_ns", "aggregation": "median",
                       "documents": bundle["N"]}, rows)
