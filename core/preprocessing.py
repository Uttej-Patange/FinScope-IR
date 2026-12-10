"""Tokenization, lowercasing, stop words, hyphen handling, stemming and
lemmatization. The SAME pipeline is applied to documents and queries.
"""
import re
import time
from collections import Counter
from functools import lru_cache

import nltk
from nltk.corpus import stopwords
from nltk.stem import PorterStemmer, WordNetLemmatizer

for _pkg in ("stopwords", "wordnet", "omw-1.4"):
    nltk.download(_pkg, quiet=True)

MARKER = re.compile(r"^--- (PAGE \d+|SHEET: .*|TABLE \d+) ---$", re.MULTILINE)
TOKEN = re.compile(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*")
# NLTK English list; negations are kept because they change meaning.
STOPWORDS = frozenset(stopwords.words("english")) - {"not", "no", "nor"}
STOPWORD_SOURCE = ("NLTK English stop-word list (179 words) minus the "
                   "negations 'not', 'no', 'nor'")

DEFAULT_CONFIG = {"lowercase": True, "stopwords": True, "hyphen": "split",
                  "normalization": "lemma", "min_length": 2}
HYPHEN_MODES = {
    "preserve": "Preserve: 'e-banking' stays one token",
    "split": "Split: 'e-banking' becomes 'e' + 'banking'",
    "normalize": "Normalize: hyphen removed, 'e-banking' becomes "
                 "'ebanking'",
}
NORMALIZATIONS = {"none": "None", "stem": "Porter stemming",
                  "lemma": "WordNet lemmatization"}
STAGES = ["Tokenization", "Lowercasing", "Stopword removal",
          "Hyphen handling", "Stemming / lemmatization"]

TOKEN_POLICY = """
- Runs of letters and digits form tokens; punctuation and symbols are
  separators (`C++` -> `C`, `7.5%` -> `7`, `5`).
- Numbers are kept as tokens (`2026`).
- Internal hyphens stay inside the token at this stage (`AI-based`) and
  are handled by the hyphen stage.
- A possessive `'s` is removed and other apostrophes are dropped
  (`bank's` -> `bank`, `don't` -> `dont`).
- Words broken across lines by a hyphen are re-joined, and the page,
  sheet and table markers added during extraction are removed.
- Non-Latin script (e.g. Hindi headers) is not tokenized.
"""
POSITION_CONVENTION = ("Positions are token offsets (0, 1, 2, ...) in the "
                       "FINAL token sequence, i.e. after stop-word removal, "
                       "hyphen handling and normalization. Queries use the "
                       "same convention.")

_stemmer = PorterStemmer()
_lemmatizer = WordNetLemmatizer()


@lru_cache(maxsize=None)
def stem(word):
    return _stemmer.stem(word)


@lru_cache(maxsize=None)
def lemmatize(word):
    """WordNet lemma with the default noun part of speech."""
    return _lemmatizer.lemmatize(word)


def tokenize(text):
    text = MARKER.sub(" ", text)
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    tokens = []
    for tok in TOKEN.findall(text):
        tok = re.sub(r"['’]s$", "", tok)
        tokens.append(tok.replace("'", "").replace("’", ""))
    return tokens


def _keep(token, config):
    if len(token) < config["min_length"]:
        return False
    return not (config["stopwords"] and token.lower() in STOPWORDS)


def run_pipeline(text, config):
    """Apply every stage; return [{stage, tokens, seconds, enabled}]."""
    out = []

    def add(name, func, enabled=True):
        start = time.perf_counter()
        tokens = func() if enabled else list(out[-1]["tokens"])
        out.append({"stage": name, "tokens": tokens, "enabled": enabled,
                    "seconds": time.perf_counter() - start})

    add("Tokenization", lambda: tokenize(text))
    add("Lowercasing", lambda: [t.lower() for t in out[-1]["tokens"]],
        config["lowercase"])
    add("Stopword removal",
        lambda: [t for t in out[-1]["tokens"] if _keep(t, config)])
    add("Hyphen handling", lambda: _hyphen(out[-1]["tokens"], config))
    norm = config["normalization"]
    func = stem if norm == "stem" else lemmatize
    add("Stemming / lemmatization",
        lambda: [func(t) for t in out[-1]["tokens"]], norm != "none")
    return out


def _hyphen(tokens, config):
    mode = config["hyphen"]
    if mode == "preserve":
        return list(tokens)
    if mode == "normalize":
        return [t.replace("-", "") for t in tokens]
    # split: the new parts pass the same stop-word / length filter
    return [p for t in tokens for p in t.split("-") if _keep(p, config)]


def preprocess(text, config):
    return run_pipeline(text, config)[-1]["tokens"]


def process_corpus(docs, config, progress=None):
    """Preprocess every document once.

    Returns (doc_tokens, surface_df, stage_stats) where surface_df maps the
    pre-normalization terms to document frequency (used for spelling
    suggestions) and stage_stats holds per-stage counts and times.
    """
    doc_tokens, surface_df = {}, Counter()
    totals = {s: {"tokens": 0, "seconds": 0.0, "vocab": set()}
              for s in STAGES}
    for i, doc in enumerate(docs):
        stages = run_pipeline(doc["raw_text"], config)
        for stage in stages:
            agg = totals[stage["stage"]]
            agg["tokens"] += len(stage["tokens"])
            agg["seconds"] += stage["seconds"]
            agg["vocab"].update(stage["tokens"])
        doc_tokens[doc["doc_id"]] = stages[-1]["tokens"]
        surface_df.update(set(stages[-2]["tokens"]))
        if progress:
            progress((i + 1) / len(docs), doc["doc_id"])
    stats = [{"Stage": s, "Tokens": totals[s]["tokens"],
              "Unique terms": len(totals[s]["vocab"]),
              "Time (s)": round(totals[s]["seconds"], 3)} for s in STAGES]
    return doc_tokens, dict(surface_df), stats


def config_label(config):
    parts = [f"lowercase={'on' if config['lowercase'] else 'off'}",
             f"stopwords={'on' if config['stopwords'] else 'off'}",
             f"hyphen={config['hyphen']}",
             f"normalization={config['normalization']}",
             f"min_length={config['min_length']}"]
    return ", ".join(parts)
