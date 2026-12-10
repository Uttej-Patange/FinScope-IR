# FinScope IR - Banking Document Intelligence

An end-to-end Information Retrieval workbench built with Streamlit on a
multi-format collection of 80 banking and financial documents (annual
reports, RBI/IFSCA regulations, stability reports, APRA statistics,
budget templates and operational forms).

Course: Information Retrieval (AIMLCZG537 / DSECLZG537), S1-26.

## Team members

| Name | ID |
|---|---|
| Uttej Shyam Patange | 2025AC05041 |
| Manjunath S G | 2025DA04173 |
| Sharmila R | 2025AC05320 |
| Bharath Raj Kumaar P S | 2025AC05683 |
| Sanskriti Singh | 2025DA04234 |

## Features

| Page | Assignment task | What it does |
|---|---|---|
| Overview | A | Live KPIs, format distribution, collection statistics, activity log |
| Document Library | A | Upload PDF/DOCX/XLSX/XLSM/XLS/CSV/TXT, validation, extraction status, filters, document detail |
| Preprocessing | B | Tokenization, lowercasing, stop words, hyphen handling, stemming/lemmatization; per-stage display and statistics; stemming vs lemmatization experiment (P@10, R@10, F1, MAP) |
| Index Explorer | B, C | Inverted, biword and positional indexes with search, pagination and statistics |
| Search Workbench | A, C | TF-IDF and Boolean retrieval with a query-processing trace; phrase search comparing biword and positional indexes; false-positive demonstration |
| Dictionary & Tolerant Retrieval | D, E | Genuine BST and B-Tree with search-path diagrams and repeated timings; edit distance, k-gram, wildcard and Soundex correction with corrected search |
| Experiments & Insights | G | All experiments, charts, the seven compulsory inferences, CSV/JSON/Markdown export |

## Folder structure

```
app.py                  entry point: theme, navigation, session state
pages/                  one file per page (01_Overview.py ... 07_Experiments.py)
core/                   retrieval logic, no Streamlit (loader, preprocessing,
                        indexes, bst, btree, tolerant retrieval, search engine,
                        evaluation, benchmark)
utils/                  session state, charts, components, formatters,
                        validators, experiment runners, insights, logging
assets/                 style.css, logo.svg
.streamlit/config.toml  theme and upload limit
data/                   documents.json (extracted text D0001-D0080),
                        metadata.csv, extracted_text/, relevance_labels.csv
tests/                  pytest unit tests for core/
```

## Requirements and installation

Python 3.10 or newer.

```bash
python -m venv .venv
.venv\Scripts\activate            # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

Tested with streamlit 1.68.0, pandas 3.0.3, plotly 6.3.0, pymupdf 1.23.8,
python-docx 1.1.2, openpyxl 3.1.2, xlrd 2.0.2 and nltk 3.8.1. NLTK
stop words and WordNet are downloaded automatically on first run (needs
internet once).

## Run

```bash
streamlit run app.py
```

Run the unit tests with `python -m pytest tests`.

## How to use

1. **Document Library**: the 80 bundled documents load automatically;
   upload more files or inspect any document.
2. **Preprocessing**: choose the configuration and press *Apply and build
   indexes* (about 30-60 s for the full collection).
3. **Index Explorer** and **Search Workbench**: inspect the indexes, run
   free-text or phrase queries and open the query trace.
4. **Dictionary & Tolerant Retrieval**: build the trees, look up terms,
   run the benchmark; correct imperfect queries and search with the
   correction.
5. **Experiments & Insights**: run the remaining experiments, read the
   seven inferences and export the results.

Changing documents or the preprocessing configuration marks the indexes
stale; searches are blocked until they are rebuilt.

## Supported file formats

PDF (PyMuPDF, per page), DOCX (paragraphs and tables), XLSX/XLSM (sheet
names and non-empty cells; macros never run), XLS (xlrd), CSV (header and
cells), TXT (UTF-8 / CP1252 decoding). Files are validated by extension,
size (50 MB) and file signature, and are held in session memory only.

## Experimental methodology

- **Relevance labels**: `data/relevance_labels.csv`, 15 banking queries
  (single-term, multi-term, phrase, domain-specific, common and no-match).
  Drafted by the assistant and verified by the student; a document is
  relevant when it discusses the topic substantively.
- **Preprocessing experiment**: six configurations, each changing one
  stage; same corpus, queries, labels and TF-IDF model; P@10, R@10,
  F1@10 and MAP.
- **Timing**: `time.perf_counter_ns()`, one warm-up call, repeated runs,
  median reported; construction, lookup and posting retrieval timed
  separately; no UI work inside timed sections.
- **Tolerant retrieval**: 23 labelled misspellings; correct, incorrect
  and uncorrected counts over all pairs; retrieval success = same top-10
  documents as the intended word.

## Known limitations

Bundled documents are pre-extracted text (original file sizes unknown);
no OCR for scanned PDFs; English-only preprocessing; noun-only
lemmatization; TF-IDF without length normalization; pure-Python trees;
indexes live in session memory and are rebuilt per session; the
evaluation set is small.
