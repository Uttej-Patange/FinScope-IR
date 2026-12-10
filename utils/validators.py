"""Input, file and workflow validation."""
from pathlib import Path

import streamlit as st

from core.document_loader import SUPPORTED
from utils.session_state import build_indexes, index_status

MAX_FILE_MB = 50
_SIGNATURES = {".pdf": (b"%PDF",), ".docx": (b"PK",), ".xlsx": (b"PK",),
               ".xlsm": (b"PK",), ".xls": (b"\xd0\xcf\x11\xe0",)}


def validate_upload(filename, data):
    """Return an error message, or None when the file is acceptable.

    Checks the extension, the size and, for binary formats, the file
    signature so that a renamed file is not trusted by its extension.
    """
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED:
        return f"unsupported file type '{ext or 'none'}'"
    if len(data) == 0:
        return "the file is empty"
    if len(data) > MAX_FILE_MB * 1024 * 1024:
        return f"larger than the {MAX_FILE_MB} MB limit"
    signatures = _SIGNATURES.get(ext)
    if signatures and not data.startswith(signatures):
        return f"content does not match a {SUPPORTED[ext]} file"
    return None


def empty_state(title, reason, action_label=None, page=None):
    """Explain why a section is empty and how to fix it (spec 16.3)."""
    st.markdown(f"<div class='empty-state'><b>{title}</b><br>{reason}</div>",
                unsafe_allow_html=True)
    if action_label and page:
        st.page_link(page, label=action_label)


def require_documents():
    if not st.session_state.documents:
        empty_state("No documents loaded",
                    "Upload files or load the bundled collection first.",
                    "Open Document Library", "pages/02_Document_Library.py")
        st.stop()


def require_indexes():
    """Stop the page unless indexes exist and match the current state."""
    require_documents()
    status = index_status()
    if status == "ready":
        return
    if status == "stale":
        reason = ("The documents or the preprocessing configuration changed "
                  "after the indexes were built, so searches are blocked "
                  "until the indexes are rebuilt.")
    else:
        reason = "Indexes have not been built for this collection yet."
    empty_state("Indexes not ready", reason, "Configure and build indexes",
                "pages/03_Preprocessing.py")
    if st.button("Build indexes now", type="primary"):
        build_indexes()
        st.rerun()
    st.stop()
