"""Page 2 - Document Library: ingestion, inventory and inspection."""
import pandas as pd
import streamlit as st

from core.document_loader import (SUPPORTED, extract_upload, find_duplicate,
                                  fingerprint)
from utils.components import page_header, section, status_pill
from utils.formatters import file_size, value_or_na
from utils.session_state import (corpus_changed, load_bundled_collection,
                                 next_doc_id)
from utils.validators import MAX_FILE_MB, validate_upload

PREVIEW_CHARS = 20000
STATUS_KIND = {"ready": "success", "warning": "warning", "failed": "error"}

page_header("Document Library", "Upload, inspect and manage the documents "
                                "used by the retrieval engine.")
ss = st.session_state
docs = ss.documents

m = st.columns(4)
m[0].metric("Total documents", len(docs))
m[1].metric("Successfully extracted",
            sum(d["extraction_status"] != "failed" for d in docs))
m[2].metric("Failed extraction",
            sum(d["extraction_status"] == "failed" for d in docs))
sizes = [d["file_size_bytes"] for d in docs if d["file_size_bytes"]]
m[3].metric("Total file size (uploads)", file_size(sum(sizes)) if sizes
            else "not available",
            help="File sizes are known only for files uploaded in this "
                 "session; the bundled collection is pre-extracted text.")


@st.dialog("Remove document")
def confirm_remove(doc_id):
    st.write(f"Remove **{doc_id}** from the collection? Indexes built from "
             "the current collection will be marked stale.")
    if st.button("Remove", type="primary"):
        ss.documents = [d for d in ss.documents if d["doc_id"] != doc_id]
        corpus_changed("Document removed", doc_id)
        st.rerun()


@st.dialog("Clear collection")
def confirm_clear():
    st.write("Remove **all** documents from this session? Indexes and "
             "experiment results become stale. Files on disk are not "
             "touched.")
    if st.button("Clear collection", type="primary"):
        ss.documents = []
        corpus_changed("Collection cleared", "all documents removed")
        st.rerun()


# --------------------------------------------------------------------------
# Upload
# --------------------------------------------------------------------------
with st.container(border=True):
    st.markdown("#### :material/cloud_upload: Upload your document "
                "collection")
    st.caption(f"Supported: {', '.join(sorted(set(SUPPORTED.values())))}. "
               f"Up to {MAX_FILE_MB} MB per file. A collection of at least "
               "50 documents is recommended. Files are held in session "
               "memory only and are never executed.")
    report = ss.get("upload_report")
    if report:
        kind = st.warning if report["failed"] else st.success
        kind(report["summary"])
        with st.expander("Details of the last upload"):
            st.markdown("\n".join(f"- {line}" for line in report["lines"]))
    # Streamlit cannot clear an uploader, so its key carries a counter:
    # a new key after each extraction draws a fresh, empty uploader.
    uploads = st.file_uploader(
        "Select files", accept_multiple_files=True,
        type=[e.lstrip(".") for e in SUPPORTED],
        key=f"w_uploader_{ss.get('upload_round', 0)}")
    c1, c2 = st.columns([1, 3])
    if c1.button("Extract and add", type="primary", disabled=not uploads):
        added = failed = skipped = 0
        lines = []
        with st.status("Extracting text ...", expanded=True) as status:
            for up in uploads:
                data = up.getvalue()
                sha = fingerprint(data)
                twin = find_duplicate(ss.documents, sha)
                if twin:
                    skipped += 1
                    line = (f"{up.name}: skipped, already in the collection "
                            f"as {twin['doc_id']} ({twin['filename']})")
                else:
                    record = extract_upload(next_doc_id(), up.name, data,
                                            validate_upload(up.name, data))
                    ss.documents.append(record)
                    ok = record["extraction_status"] != "failed"
                    added += ok
                    failed += not ok
                    line = (f"{record['doc_id']} {up.name}: "
                            f"{record['extraction_status']}"
                            + ("" if ok else f" ({record['error']})"))
                lines.append(line)
                st.write(line)
            status.update(label="Extraction complete", state="complete")
        summary = (f"Upload complete: {added} added, {failed} failed, "
                   f"{skipped} skipped as duplicates.")
        if failed:
            summary += (" Failed files are listed with status 'failed'; the "
                        "rest of the collection remains usable.")
        ss.upload_report = {"summary": summary, "lines": lines,
                            "failed": failed}
        if added or failed:
            corpus_changed("Documents uploaded", f"{added} added, {failed} "
                           f"failed, {skipped} duplicates skipped")
        ss.upload_round = ss.get("upload_round", 0) + 1
        st.rerun()
    has_bundled = any(d["source"] == "Bundled collection" for d in docs)
    if not has_bundled and c2.button("Load bundled collection (80 "
                                     "documents)"):
        uploaded = list(docs)
        load_bundled_collection()          # replaces ss.documents
        for d in uploaded:                 # keep uploads, re-number clashes
            if any(b["doc_id"] == d["doc_id"] for b in ss.documents):
                d["doc_id"] = next_doc_id()
            ss.documents.append(d)
        st.rerun()

if not docs:
    st.info("No documents yet. Upload files or load the bundled "
            "collection.")
    st.stop()

# --------------------------------------------------------------------------
# Inventory
# --------------------------------------------------------------------------
section("Documents")
f = st.columns([2, 1, 1, 1])
text = f[0].text_input("Search by filename or ID", "")
types = f[1].multiselect("File type",
                         sorted({d["file_type"] for d in docs}))
statuses = f[2].multiselect("Extraction status",
                            ["ready", "warning", "failed"])
sort = f[3].selectbox("Sort by", ["Document ID", "Name", "Size",
                                  "Words", "Upload time"])

rows = [d for d in docs
        if (not text or text.lower() in d["filename"].lower()
            or text.lower() in d["doc_id"].lower())
        and (not types or d["file_type"] in types)
        and (not statuses or d["extraction_status"] in statuses)]
sort_key = {"Document ID": lambda d: d["doc_id"],
            "Name": lambda d: d["filename"].lower(),
            "Size": lambda d: d["file_size_bytes"] or 0,
            "Words": lambda d: -d["word_count"],
            "Upload time": lambda d: d["uploaded_at"] or ""}[sort]
rows.sort(key=sort_key)

table = pd.DataFrame([{
    "Document ID": d["doc_id"], "Document name": d["filename"],
    "Format": d["file_type"], "Category": d["category"],
    "File size": file_size(d["file_size_bytes"]),
    "Words": d["word_count"], "Status": d["extraction_status"],
    "Source": d["source"]} for d in rows])
st.caption(f"{len(rows)} of {len(docs)} documents. Select a row to see "
           "its details.")
event = st.dataframe(table, hide_index=True, width="stretch",
                     on_select="rerun", selection_mode="single-row",
                     key="w_doc_table")
selected = event.selection.rows if event else []
if selected and selected[0] < len(rows):     # selection may predate filters
    ss.selected_doc = rows[selected[0]]["doc_id"]

# --------------------------------------------------------------------------
# Detail
# --------------------------------------------------------------------------
by_id = {d["doc_id"]: d for d in docs}
doc_id = ss.get("selected_doc")
if doc_id not in by_id:
    doc_id = rows[0]["doc_id"] if rows else None
if doc_id is None:
    st.stop()
doc = by_id[doc_id]

section(f"Document detail: {doc['doc_id']}")
left, right = st.columns([1, 2])
with left:
    with st.container(border=True):
        st.markdown(status_pill(doc["extraction_status"].capitalize(),
                                STATUS_KIND[doc["extraction_status"]]),
                    unsafe_allow_html=True)
        meta = [("Document ID", doc["doc_id"]),
                ("Original filename", doc["filename"]),
                ("Format", doc["file_type"]), ("Category", doc["category"]),
                ("Source", doc["source"]),
                ("File size", file_size(doc["file_size_bytes"])),
                ("Uploaded at", value_or_na(doc["uploaded_at"])),
                ("Word count", f"{doc['word_count']:,}"),
                ("Page count", value_or_na(doc["page_count"])),
                ("Sheet count", value_or_na(doc["sheet_count"])),
                ("SHA-256 fingerprint", value_or_na(doc.get("sha256")))]
        st.dataframe(pd.DataFrame([(f, str(v)) for f, v in meta],
                                  columns=["Field", "Value"]),
                     hide_index=True, width="stretch")
        for w in doc["extraction_warnings"]:
            st.warning(w)
        if doc["error"]:
            st.error(doc["error"])
        if st.button("Remove this document"):
            confirm_remove(doc["doc_id"])
with right:
    text_all = doc["raw_text"]
    st.text_area("Extracted text preview", text_all[:3000], height=300,
                 disabled=True)
    with st.expander(f"Full text ({len(text_all):,} characters)"):
        pages = max(1, -(-len(text_all) // PREVIEW_CHARS))
        page = st.number_input(f"Part (1-{pages}, {PREVIEW_CHARS:,} "
                               "characters each)", 1, pages, 1)
        start = (page - 1) * PREVIEW_CHARS
        st.text(text_all[start:start + PREVIEW_CHARS])

with st.expander("Collection management"):
    st.caption("Clearing removes every document from this session.")
    if st.button("Clear collection"):
        confirm_clear()
