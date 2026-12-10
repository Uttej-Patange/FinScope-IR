"""Text extraction, document records and the bundled collection."""
import hashlib
import json
import re
from datetime import datetime
from io import BytesIO
from pathlib import Path

import pandas as pd

SUPPORTED = {".pdf": "PDF", ".docx": "DOCX", ".xlsx": "XLSX",
             ".xlsm": "XLSM", ".xls": "XLS", ".csv": "CSV", ".txt": "TXT"}
PAGE_MARK = re.compile(r"^--- PAGE \d+ ---$", re.MULTILINE)
SHEET_MARK = re.compile(r"^--- SHEET: .* ---$", re.MULTILINE)
MIN_WORDS = 20

# Category assigned from the filename; first matching rule wins.
CATEGORY_RULES = [
    (r"^xlsx_.*apra|^01apptiv", "Financial statistics"),
    (r"^xlsx_|^docx_.*(budget|financial_plan)",
     "Budgets and financial templates"),
    (r"^docx_", "Forms and operational guidelines"),
    (r"annual|^0ar|ar 20|boards-report|managements-discussion|brsr",
     "Annual reports"),
    (r"md[0-9a-f]{8}|master_direction|ifsca|policy on deposits|mitc|cpcr"
     r"|financial_literacy", "Regulations and policies"),
    (r"^01mpr|^0fsr|^0rtp|stability|little_data|analyst|^chapter"
     r"|^contents", "Economic and stability reports"),
]


def categorise(filename):
    name = filename.lower()
    for pattern, category in CATEGORY_RULES:
        if re.search(pattern, name):
            return category
    return "General banking documents"


def extract_text(filename, data):
    """Return the text of a file given its name and raw bytes."""
    ext = Path(filename).suffix.lower()

    if ext == ".pdf":
        import fitz
        with fitz.open(stream=data, filetype="pdf") as pdf:
            return "\n\n".join(
                f"--- PAGE {i + 1} ---\n{page.get_text('text')}"
                for i, page in enumerate(pdf)).strip()

    if ext == ".docx":
        from docx import Document
        doc = Document(BytesIO(data))
        parts = [p.text for p in doc.paragraphs if p.text.strip()]
        for n, table in enumerate(doc.tables, start=1):
            parts.append(f"--- TABLE {n} ---")
            for row in table.rows:
                parts.append(" | ".join(
                    cell.text.replace("\n", " / ").strip()
                    for cell in row.cells))
        return "\n".join(parts).strip()

    if ext in {".xlsx", ".xlsm"}:
        from openpyxl import load_workbook
        wb = load_workbook(BytesIO(data), data_only=True, read_only=True)
        parts = []
        for ws in wb.worksheets:
            parts.append(f"--- SHEET: {ws.title} ---")
            for row in ws.iter_rows(values_only=True):
                values = ["" if v is None else str(v).strip() for v in row]
                if any(values):
                    parts.append(" | ".join(v for v in values if v))
        return "\n".join(parts).strip()

    if ext == ".xls":
        book = pd.ExcelFile(BytesIO(data), engine="xlrd")
        parts = []
        for sheet in book.sheet_names:
            df = pd.read_excel(book, sheet_name=sheet, header=None,
                               dtype=str).fillna("")
            parts.append(f"--- SHEET: {sheet} ---")
            for row in df.itertuples(index=False):
                values = [v.strip() for v in row if v.strip()]
                if values:
                    parts.append(" | ".join(values))
        return "\n".join(parts).strip()

    if ext == ".csv":
        df = pd.read_csv(BytesIO(data), dtype=str).fillna("")
        rows = [" | ".join(df.columns)]
        rows += [" | ".join(v for v in r if v)
                 for r in df.itertuples(index=False)]
        return "\n".join(rows).strip()

    if ext == ".txt":
        for encoding in ("utf-8-sig", "utf-8", "cp1252"):
            try:
                return data.decode(encoding).strip()
            except UnicodeDecodeError:
                continue
        return data.decode("latin-1", errors="replace").strip()

    raise ValueError(f"Unsupported file type: {ext}")


def fingerprint(data):
    """SHA-256 of the file bytes: identifies a file whatever its name."""
    return hashlib.sha256(data).hexdigest()


def find_duplicate(records, sha256):
    """Record already holding a file with this fingerprint, or None."""
    return next((r for r in records if r.get("sha256") == sha256), None)


def make_record(doc_id, filename, text, source, size_bytes=None,
                uploaded_at=None, error=None, sha256=None):
    """Document record (spec 14.1). Unknown values stay None."""
    text = text or ""
    words = len(text.split())
    status, warnings = "ready", []
    if error:
        status = "failed"
    elif not text.strip():
        status = "failed"
        error = ("No extractable text: the file may be scanned or "
                 "image-only (OCR required).")
    elif words < MIN_WORDS:
        status = "warning"
        warnings.append(f"Only {words} words extracted; the file may be "
                        "scanned or mostly images.")
    return {
        "doc_id": doc_id,
        "filename": filename,
        "file_type": SUPPORTED.get(Path(filename).suffix.lower(), "OTHER"),
        "category": categorise(filename),
        "source": source,
        "file_size_bytes": size_bytes,
        "sha256": sha256,
        "uploaded_at": uploaded_at,
        "extraction_status": status,
        "raw_text": text,
        "page_count": len(PAGE_MARK.findall(text)) or None,
        "sheet_count": len(SHEET_MARK.findall(text)) or None,
        "word_count": words,
        "extraction_warnings": warnings,
        "error": error,
    }


def load_bundled(path):
    """Load the pre-extracted collection shipped in data/documents.json."""
    records = json.loads(Path(path).read_text(encoding="utf-8"))
    # source_sha256 is the fingerprint of the original file, so uploading
    # the original of a bundled document is recognised as a duplicate.
    return [make_record(r["doc_id"], r["filename"], r["text"],
                        source="Bundled collection",
                        sha256=r.get("source_sha256"))
            for r in records]


def extract_upload(doc_id, filename, data, error=None):
    """Extract an uploaded file into a record; failures become records.

    A validation error passed in is recorded without extracting.
    """
    now = datetime.now().isoformat(timespec="seconds")
    text = ""
    if error is None:
        try:
            text = extract_text(filename, data)
        except Exception as exc:          # corrupt or malformed file
            error = f"Extraction failed: {exc}"
    return make_record(doc_id, filename, text, source="Uploaded",
                       size_bytes=len(data), uploaded_at=now, error=error,
                       sha256=fingerprint(data))
