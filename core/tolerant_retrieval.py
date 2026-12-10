"""Tolerant retrieval: edit distance, k-gram index, wildcards, Soundex.

The vocabulary is the set of indexed surface terms (after tokenization,
lowercasing, stop-word removal and hyphen handling, before stemming or
lemmatization), so suggestions are real words that occur in the
collection. A corrected query is then run through the normal pipeline.
"""
import time
from collections import Counter, defaultdict
from fnmatch import fnmatchcase

METHODS = {
    "edit": "Edit distance (k-gram candidates, Levenshtein verification)",
    "kgram": "K-gram overlap (Jaccard coefficient)",
    "soundex": "Phonetic (American Soundex)",
    "wildcard": "Wildcard (k-gram index + post-filter)",
}
WILDCARD_SEMANTICS = (
    "`*` matches any sequence of characters and may appear anywhere, any "
    "number of times: prefix (`pay*`), suffix (`*ment`), infix "
    "(`reg*tion`) and multiple (`*bank*`). Padding: `$` marks the start and "
    "end of a word. Candidates are the terms containing every k-gram of "
    "the pattern; a post-filter then rejects terms whose k-grams occur in "
    "the wrong order.")
SOUNDEX_NOTE = (
    "American Soundex keeps the first letter and encodes the following "
    "consonants as digits (b f p v = 1, c g j k q s x z = 2, d t = 3, "
    "l = 4, m n = 5, r = 6), dropping vowels, h, w and y. It assumes "
    "English pronunciation, needs the first letter to be right and is "
    "coarse: many unrelated terms share a code.")

# (misspelled, intended): typos, dropped letters and phonetic spellings
TEST_PAIRS = [
    ("intrest", "interest"), ("depost", "deposit"),
    ("finacial", "financial"), ("liquidty", "liquidity"),
    ("regulaton", "regulation"), ("mortage", "mortgage"),
    ("inflaton", "inflation"), ("paymnt", "payment"),
    ("investmnt", "investment"), ("insurence", "insurance"),
    ("goverment", "government"), ("acount", "account"),
    ("cradit", "credit"), ("frawd", "fraud"), ("custmer", "customer"),
    ("monetery", "monetary"), ("bankng", "banking"),
    ("capitel", "capital"), ("dividand", "dividend"),
    ("recievable", "receivable"), ("comission", "commission"),
    ("guarentee", "guarantee"), ("nomine", "nominee"),
]


def kgrams(word, k):
    padded = f"${word}$"
    return [padded[i:i + k] for i in range(len(padded) - k + 1)]


def build(surface_df, k=3):
    """Vocabulary (alphabetic terms) with k-gram and Soundex indexes."""
    vocab = {w: df for w, df in surface_df.items()
             if w.isalpha() and len(w) > 1}
    kgram_index, soundex_index = defaultdict(set), defaultdict(list)
    for word in vocab:
        for gram in kgrams(word, k):
            kgram_index[gram].add(word)
        soundex_index[soundex(word)].append(word)
    return {"k": k, "vocab": vocab, "kgram": dict(kgram_index),
            "soundex": dict(soundex_index)}


def edit_matrix(a, b):
    """Levenshtein table: insertion, deletion, substitution cost 1."""
    m = [[i + j if i * j == 0 else 0 for j in range(len(b) + 1)]
         for i in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            m[i][j] = min(m[i - 1][j] + 1, m[i][j - 1] + 1,
                          m[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
    return m


def edit_distance(a, b):
    return edit_matrix(a, b)[-1][-1]


def kgram_candidates(word, tol, min_jaccard=0.3):
    """Candidate generation: terms sharing k-grams, with Jaccard score."""
    k = tol["k"]
    grams = set(kgrams(word, k))
    shared = Counter(w for g in grams for w in tol["kgram"].get(g, ()))
    out = []
    for term, common in shared.items():
        jaccard = common / (len(grams) + len(set(kgrams(term, k))) - common)
        if jaccard >= min_jaccard:
            out.append((term, jaccard))
    return out


def suggest(word, tol, method="edit", max_distance=2, min_jaccard=0.3,
            top=5):
    """Ranked suggestions [{Term, Edit distance, Score, Frequency}].

    edit   : candidates by k-gram Jaccard, verified and ranked by edit
             distance (ties: higher document frequency, then alphabetical)
    kgram  : ranked by Jaccard (ties: higher frequency)
    soundex: same Soundex code, ranked by edit distance then frequency
    """
    vocab = tol["vocab"]
    if method == "soundex":
        pool = [(t, None) for t in tol["soundex"].get(soundex(word), [])]
    else:
        pool = kgram_candidates(word, tol, min_jaccard)
    rows = [{"Term": t, "Edit distance": edit_distance(word, t),
             "Score": round(j, 3) if j is not None else None,
             "Frequency": vocab[t]} for t, j in pool]
    if method == "edit":
        rows = [r for r in rows if r["Edit distance"] <= max_distance]
        rows.sort(key=lambda r: (r["Edit distance"], -r["Frequency"],
                                 r["Term"]))
    elif method == "kgram":
        rows.sort(key=lambda r: (-r["Score"], -r["Frequency"], r["Term"]))
    else:
        rows.sort(key=lambda r: (r["Edit distance"], -r["Frequency"],
                                 r["Term"]))
    return rows[:top], len(pool)


def wildcard(pattern, tol):
    """Return (k-grams used, candidate terms, matching terms)."""
    k = tol["k"]
    pieces = f"${pattern}$".split("*")
    grams = sorted({p[i:i + k] for p in pieces
                    for i in range(len(p) - k + 1)})
    if not grams:
        return grams, set(), []
    candidates = set.intersection(
        *(tol["kgram"].get(g, set()) for g in grams))
    matches = sorted(w for w in candidates if fnmatchcase(w, pattern))
    return grams, candidates, matches


_CODES = {c: d for d, letters in {"1": "bfpv", "2": "cgjkqsxz", "3": "dt",
                                  "4": "l", "5": "mn", "6": "r"}.items()
          for c in letters}


def soundex(word):
    word = word.lower()
    if not word:
        return ""
    code, last = word[0].upper(), _CODES.get(word[0], "")
    for char in word[1:]:
        digit = _CODES.get(char, "")
        if digit and digit != last:
            code += digit
        if char not in "hw":          # h and w do not separate equal codes
            last = digit
    return (code + "000")[:4]


def correct_query(query, tol, method="edit"):
    """Correct every query word. Returns rows and the corrected query."""
    rows, words = [], []
    for word in query.lower().split():
        if "*" in word:
            matches = wildcard(word, tol)[2]
            status = "expanded" if matches else "no match"
            rows.append({"Word": word, "Status": status,
                         "Replacement": " OR ".join(matches[:10]),
                         "Edit distance": None})
            words.append(word)
            continue
        if word in tol["vocab"]:
            rows.append({"Word": word, "Status": "in vocabulary",
                         "Replacement": word, "Edit distance": 0})
            words.append(word)
            continue
        best = suggest(word, tol, method, top=1)[0]
        if best:
            rows.append({"Word": word, "Status": "corrected",
                         "Replacement": best[0]["Term"],
                         "Edit distance": best[0]["Edit distance"]})
            words.append(best[0]["Term"])
        else:
            rows.append({"Word": word, "Status": "no candidate",
                         "Replacement": word, "Edit distance": None})
            words.append(word)
    return rows, " ".join(words)


def evaluate(tol, search_fn, pairs=TEST_PAIRS, methods=("edit", "kgram",
                                                        "soundex")):
    """Correction accuracy and retrieval success after correction.

    search_fn(text) -> list of doc ids (top 10). Retrieval succeeds when
    the corrected word returns the same top-10 documents as the intended
    word. Pairs whose intended word is not in the vocabulary are skipped.
    """
    valid = [(w, t) for w, t in pairs if t in tol["vocab"]]
    expected = {t: search_fn(t) for _, t in valid}
    detail, summary = [], []
    for method in methods:
        counts = Counter()
        seconds = 0.0
        for wrong, target in valid:
            start = time.perf_counter()
            best = suggest(wrong, tol, method, top=1)[0]
            seconds += time.perf_counter() - start
            got = best[0]["Term"] if best else None
            if got is None:
                outcome = "uncorrected"
            elif got == target:
                outcome = "correct"
            else:
                outcome = "incorrect"
            counts[outcome] += 1
            retrieved = got is not None and search_fn(got) == \
                expected[target]
            counts["retrieval"] += retrieved
            detail.append({"Method": METHODS[method], "Misspelled": wrong,
                           "Intended": target, "Suggested": got or "-",
                           "Outcome": outcome,
                           "Same top-10 results": retrieved})
        n = len(valid)
        summary.append({
            "Method": METHODS[method], "Imperfect queries": n,
            "Correct": counts["correct"], "Incorrect": counts["incorrect"],
            "Uncorrected": counts["uncorrected"],
            "Correction success rate": counts["correct"] / n if n else 0,
            "Retrieval success after correction":
                counts["retrieval"] / n if n else 0,
            "Avg correction time (ms)": seconds / n * 1000 if n else 0,
        })
    return summary, detail, len(pairs) - len(valid)
