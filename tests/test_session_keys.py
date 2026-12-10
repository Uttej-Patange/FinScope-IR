"""Enforce the session-state naming rule documented in session_state.py.

Widgets and forms store their value in st.session_state under their key,
so a widget key equal to an app-state key breaks the app. Rule: every
widget/form key starts with "w_"; app state never uses that prefix unless
it is pre-setting a widget's value.
"""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PREFIX = "w_"
SOURCES = [ROOT / "app.py", *(ROOT / "pages").glob("*.py"),
           *(ROOT / "utils").glob("*.py")]
# Helpers that forward their argument as a widget key.
KEY_FORWARDING = {"form", "paginate"}


def _literal_prefix(node):
    """Leading literal text of a str constant or f-string, else None."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr) and node.values and isinstance(
            node.values[0], ast.Constant):
        return node.values[0].value
    return None


def _is_session(node):
    return (isinstance(node, ast.Name) and node.id == "ss") or (
        isinstance(node, ast.Attribute) and node.attr == "session_state")


def _collect():
    widget_keys, state_keys = set(), set()
    for path in SOURCES:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                for kw in node.keywords:
                    if kw.arg == "key":
                        text = _literal_prefix(kw.value)
                        if text is not None:
                            widget_keys.add((path.name, text))
                func = node.func
                name = getattr(func, "attr", getattr(func, "id", None))
                if name in KEY_FORWARDING and len(node.args) >= 1:
                    index = 0 if name == "form" else 1
                    if len(node.args) > index:
                        text = _literal_prefix(node.args[index])
                        if text is not None:
                            widget_keys.add((path.name, text))
                if (isinstance(func, ast.Attribute) and _is_session(
                        func.value) and func.attr in ("get", "pop",
                                                      "setdefault")
                        and node.args):
                    text = _literal_prefix(node.args[0])
                    if text is not None:
                        state_keys.add(text)
            if (isinstance(node, ast.Attribute) and _is_session(node.value)
                    and isinstance(node.ctx, ast.Store)):
                state_keys.add(node.attr)
    return widget_keys, state_keys


def test_every_widget_key_has_prefix():
    widget_keys, _ = _collect()
    assert widget_keys, "no widget keys found; the scan is broken"
    bad = sorted(k for k in widget_keys if not k[1].startswith(PREFIX))
    assert not bad, f"widget/form keys without '{PREFIX}': {bad}"


def test_app_state_does_not_use_widget_prefix():
    widget_keys, state_keys = _collect()
    widget_names = {k for _, k in widget_keys}
    bad = sorted(k for k in state_keys
                 if k.startswith(PREFIX) and k not in widget_names)
    assert not bad, f"app-state keys using '{PREFIX}': {bad}"
