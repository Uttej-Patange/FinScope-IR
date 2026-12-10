import json

from core.document_loader import (categorise, extract_text, extract_upload,
                                  find_duplicate, fingerprint,
                                  load_bundled, make_record)


def test_txt_and_csv_extraction():
    assert extract_text("a.txt", b"Repo rate") == "Repo rate"
    text = extract_text("a.csv", b"bank,rate\nSBI,6.5\n")
    assert "bank | rate" in text and "SBI | 6.5" in text


def test_empty_text_is_failed_not_silent():
    record = make_record("D9999", "scan.pdf", "", "Uploaded")
    assert record["extraction_status"] == "failed"
    assert "OCR" in record["error"]


def test_categories_from_filenames():
    assert categorise("PDF_09_SBI_Annual_Report_FY2024-25.pdf") == \
        "Annual reports"
    assert categorise("XLSX_01_APRA_Quarterly_ADI.xlsx") == \
        "Financial statistics"


def test_duplicates_detected_by_content_not_name():
    first = extract_upload("D0001", "rates.txt", b"Repo rate is 6.5")
    docs = [first]
    renamed = extract_upload("D0002", "copy of rates.txt",
                             b"Repo rate is 6.5")
    assert find_duplicate(docs, renamed["sha256"]) is first
    changed = extract_upload("D0003", "rates.txt", b"Repo rate is 6.25")
    assert find_duplicate(docs, changed["sha256"]) is None


def test_bundled_documents_keep_source_fingerprint(tmp_path):
    original = b"%PDF-1.4 original bytes"
    path = tmp_path / "documents.json"
    path.write_text(json.dumps([{
        "doc_id": "D0001", "filename": "policy.pdf", "file_type": "PDF",
        "text": "Policy on deposits " * 10,
        "source_sha256": fingerprint(original)}]), encoding="utf-8")
    assert load_bundled(path)[0]["sha256"] == fingerprint(original)
