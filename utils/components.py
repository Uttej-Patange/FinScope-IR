"""Reusable UI pieces: page header, status pill, cards, tree diagrams."""
import html

import streamlit as st

from utils.session_state import COLLECTION_NAME, system_status

_ACTIVE, _VISITED, _FOUND, _MISS, _PLAIN = (
    "#3478F6", "#3478F6", "#16A36A", "#DC4C4C", "#F1F5F9")


def status_pill(text, kind):
    return (f"<span class='pill pill-{kind}'>"
            f"<span class='dot'></span>{html.escape(text)}</span>")


def page_header(title, subtitle):
    """Title, one-line description, collection name and system state."""
    status, kind = system_status()
    docs = st.session_state.documents
    collection = (f"{COLLECTION_NAME} ({len(docs)} documents)" if docs
                  else "No collection loaded")
    st.markdown(
        f"<div class='page-header'><div><h1>{html.escape(title)}</h1>"
        f"<p class='subtitle'>{html.escape(subtitle)}</p></div>"
        f"<div class='header-meta'><span class='meta-label'>Collection"
        f"</span><span class='meta-value'>{html.escape(collection)}</span>"
        f"{status_pill(status, kind)}</div></div>",
        unsafe_allow_html=True)


def section(title, caption=None):
    st.markdown(f"<h3 class='section'>{html.escape(title)}</h3>",
                unsafe_allow_html=True)
    if caption:
        st.caption(caption)


def inference_panel(interpretation, inference, limitations):
    """Spec 11.8: the caller draws the evidence (table/chart) first."""
    st.markdown(f"**Interpretation.** {interpretation}")
    st.markdown(f"<div class='inference'><b>Inference.</b> {inference}"
                "</div>", unsafe_allow_html=True)
    st.markdown(f"**Limitations.** {limitations}")


def pipeline(stages):
    """stages: [(name, explanation, state)], state in done/current/..."""
    cells = "".join(
        f"<div class='stage stage-{state}'><div class='stage-name'>"
        f"{i}. {html.escape(name)}</div><div class='stage-state'>"
        f"{state.capitalize()}</div><div class='stage-text'>"
        f"{html.escape(text)}</div></div>"
        for i, (name, text, state) in enumerate(stages, start=1))
    st.markdown(f"<div class='pipeline'>{cells}</div>",
                unsafe_allow_html=True)


def result_card(rank, doc, score, matched, snippet_html):
    score_txt = (f"TF-IDF score {score:.3f}" if score is not None
                 else "Unranked (Boolean match)")
    st.markdown(
        f"<div class='result-card'><div class='result-title'>{rank}. "
        f"<span class='mono'>{doc['doc_id']}</span> &middot; "
        f"{html.escape(doc['filename'])}</div><div class='result-meta'>"
        f"{doc['file_type']} &middot; {doc['word_count']:,} words &middot; "
        f"{html.escape(doc['category'])} &middot; {score_txt}</div>"
        f"<div class='snippet'>{snippet_html}</div><div class='result-meta'>"
        f"Matched terms: "
        + " ".join(f"<code>{html.escape(t)}</code>" for t in matched)
        + "</div></div>", unsafe_allow_html=True)


# --------------------------------------------------------------------------
# Graphviz (DOT) diagrams of the real tree objects
# --------------------------------------------------------------------------
def _q(text):
    return '"' + str(text).replace('"', "'") + '"'


def _node(name, label, fill=_PLAIN, font="#202938", shape="box"):
    return (f"{name} [label={_q(label)}, shape={shape}, style=\"rounded,"
            f"filled\", fillcolor=\"{fill}\", fontcolor=\"{font}\", "
            "fontname=\"Helvetica\", fontsize=11];")


def bst_path_dot(path, found, key, max_nodes=30):
    """Search path of a BST with the sibling of every visited node."""
    lines = ["digraph BST {", "rankdir=TB; nodesep=0.25; ranksep=0.3;"]
    shown = path if len(path) <= max_nodes else (
        path[:max_nodes // 2] + [None] + path[-max_nodes // 2:])
    prev = None
    for i, node in enumerate(shown):
        name = f"n{i}"
        if node is None:
            lines.append(_node(name, f"... {len(path) - max_nodes} more "
                               "nodes ...", shape="plaintext"))
        else:
            last = i == len(shown) - 1
            fill = _FOUND if (last and found) else _VISITED
            lines.append(_node(name, node.key, fill, "#FFFFFF"))
            nxt = shown[i + 1] if i + 1 < len(shown) else None
            for side, child in (("<", node.left), (">", node.right)):
                if child is not None and child is not nxt:
                    sib = f"s{i}{'l' if side == '<' else 'r'}"
                    lines.append(_node(sib, child.key))
                    lines.append(f"{name} -> {sib} [label=\"{side}\", "
                                 "color=\"#94A3B8\"];")
        if prev is not None:
            lines.append(f"{prev} -> {name} [color=\"{_ACTIVE}\", "
                         "penwidth=2];")
        prev = name
    if not found:
        lines.append(_node("miss", f"'{key}' not found", _MISS, "#FFFFFF"))
        if prev:
            lines.append(f"{prev} -> miss [color=\"{_MISS}\", "
                         "style=dashed];")
    lines.append("}")
    return "\n".join(lines)


def _keys_label(keys, limit=11):
    if len(keys) > limit:
        keys = keys[:5] + ["..."] + keys[-5:]
    return " | ".join(keys)


def btree_path_dot(path, found, key):
    """Visited B-Tree nodes (multi-key) with the child index taken."""
    lines = ["digraph BTree {", "rankdir=TB; nodesep=0.3; ranksep=0.35;"]
    for i, (node, idx) in enumerate(path):
        last = i == len(path) - 1
        fill = _FOUND if (last and found) else _VISITED
        lines.append(_node(f"n{i}", _keys_label(node.keys), fill, "#FFFFFF"))
        if node.children and not last:
            n_child = len(node.children)
            lines.append(f"n{i} -> n{i + 1} [label=\" child {idx + 1} of "
                         f"{n_child}\", color=\"{_ACTIVE}\", penwidth=2];")
    if not found:
        lines.append(_node("miss", f"'{key}' not found", _MISS, "#FFFFFF"))
        lines.append(f"n{len(path) - 1} -> miss [color=\"{_MISS}\", "
                     "style=dashed];")
    lines.append("}")
    return "\n".join(lines)


def bst_full_dot(root):
    lines = ["digraph BST {", "nodesep=0.2; ranksep=0.3;"]
    stack, ids = [root], {}
    while stack:
        node = stack.pop()
        name = ids.setdefault(id(node), f"n{len(ids)}")
        lines.append(_node(name, node.key))
        for side, child in (("<", node.left), (">", node.right)):
            if child is not None:
                child_name = ids.setdefault(id(child), f"n{len(ids)}")
                lines.append(f"{name} -> {child_name} [label=\"{side}\"];")
                stack.append(child)
    lines.append("}")
    return "\n".join(lines)


def btree_full_dot(root):
    lines = ["digraph BTree {", "nodesep=0.2; ranksep=0.35;"]
    stack, ids = [root], {}
    while stack:
        node = stack.pop()
        name = ids.setdefault(id(node), f"n{len(ids)}")
        lines.append(_node(name, _keys_label(node.keys)))
        for child in node.children:
            child_name = ids.setdefault(id(child), f"n{len(ids)}")
            lines.append(f"{name} -> {child_name};")
            stack.append(child)
    lines.append("}")
    return "\n".join(lines)
