"""Application entry point: configuration, theme, navigation, global state.

Run with:  streamlit run app.py
"""
from pathlib import Path

import streamlit as st

from utils.session_state import COLLECTION_NAME, init, reset_workspace
from utils.session_state import index_status, system_status

APP_NAME = "FinScope IR"        # also in assets/logo.svg
APP_VERSION = "1.0.0"
ASSETS = Path(__file__).resolve().parent / "assets"

PAGES = [
    ("pages/01_Overview.py", "Overview", ":material/dashboard:"),
    ("pages/02_Document_Library.py", "Document Library",
     ":material/folder_open:"),
    ("pages/03_Preprocessing.py", "Preprocessing", ":material/filter_alt:"),
    ("pages/04_Index_Explorer.py", "Index Explorer", ":material/database:"),
    ("pages/05_Search_Workbench.py", "Search Workbench",
     ":material/search:"),
    ("pages/06_Dictionary_Tolerant.py", "Dictionary & Tolerant Retrieval",
     ":material/account_tree:"),
    ("pages/07_Experiments.py", "Experiments & Insights",
     ":material/insights:"),
]


@st.dialog("Reset workspace")
def confirm_reset():
    st.write("This removes the current in-session collection, all indexes, "
             "search history and experiment results. Files on disk are not "
             "touched. You can reload the bundled collection afterwards from "
             "the Document Library.")
    left, right = st.columns(2)
    if left.button("Cancel", width="stretch"):
        st.rerun()
    if right.button("Reset workspace", type="primary", width="stretch"):
        reset_workspace()
        st.rerun()


def sidebar_footer():
    docs = st.session_state.documents
    status, _ = system_status()
    with st.sidebar:
        st.divider()
        st.markdown(
            f"<div class='side-status'>Status: <b>{status}</b><br>"
            f"Collection: <b>{COLLECTION_NAME if docs else 'none'}</b><br>"
            f"Documents: <b>{len(docs)}</b><br>"
            f"Indexes: <b>{index_status()}</b><br>"
            f"Version {APP_VERSION}</div>", unsafe_allow_html=True)
        if st.button("Reset Workspace", width="stretch"):
            confirm_reset()


def main():
    st.set_page_config(page_title=APP_NAME, layout="wide",
                       initial_sidebar_state="expanded")
    css = (ASSETS / "style.css").read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
    st.logo(str(ASSETS / "logo.svg"), size="large")
    init()
    nav = st.navigation([st.Page(path, title=title, icon=icon)
                         for path, title, icon in PAGES])
    sidebar_footer()
    nav.run()


main()
