"""Formatting helpers: sizes, times, snippets and highlighting."""
import html
import re

NA = "not available"


def file_size(n_bytes):
    if n_bytes is None:
        return NA
    for unit in ("B", "KB", "MB", "GB"):
        if n_bytes < 1024 or unit == "GB":
            return f"{n_bytes:,.0f} {unit}" if unit == "B" else \
                f"{n_bytes:,.1f} {unit}"
        n_bytes /= 1024
    return NA


def ms(value):
    return f"{value:.3f} ms"


def value_or_na(value):
    return NA if value in (None, "") else value


def snippet(text, words, width=180):
    """HTML snippet around the first query word, words highlighted."""
    words = [w for w in words if len(w) > 1]
    if not words:
        return html.escape(text[:width * 2])
    pattern = re.compile(
        r"\b(" + "|".join(re.escape(w[:max(4, len(w) - 2)]) for w in words)
        + r")\w*", re.IGNORECASE)
    match = pattern.search(text)
    start = max(0, match.start() - width) if match else 0
    part = text[start:start + width * 2]
    part = re.sub(r"--- (PAGE \d+|SHEET: [^-]*|TABLE \d+) ---", " ", part)
    part = " ".join(part.split())
    escaped = html.escape(part)
    marked = pattern.sub(lambda m: f"<mark>{m.group(0)}</mark>", escaped)
    prefix = "... " if start else ""
    return prefix + marked + " ..."


def token_diff(before, after):
    """HTML: tokens removed between two stages struck through."""
    remaining = list(after)
    out = []
    for tok in before:
        if remaining and remaining[0] == tok:
            out.append(f"<span class='tok'>{html.escape(tok)}</span>")
            remaining.pop(0)
        else:
            out.append(f"<span class='tok tok-removed'>{html.escape(tok)}"
                       "</span>")
    return " ".join(out)


def token_changes(before, after):
    """HTML for stages that map 1:1 (lowercase, stemming): changes marked."""
    if len(before) != len(after):
        return tokens_html(after)
    out = []
    for a, b in zip(before, after):
        cls = "tok tok-changed" if a != b else "tok"
        title = f" title='{html.escape(a)}'" if a != b else ""
        out.append(f"<span class='{cls}'{title}>{html.escape(b)}</span>")
    return " ".join(out)


def tokens_html(tokens):
    return " ".join(f"<span class='tok'>{html.escape(t)}</span>"
                    for t in tokens)
