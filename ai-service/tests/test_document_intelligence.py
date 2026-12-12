from pathlib import Path
from unittest.mock import patch

import pandas as pd
from fastapi.testclient import TestClient

from app.processors.document_processor import process_document
from app.validation.invoice_validator import validate_invoice
from app import main


def test_csv_processing(tmp_path: Path):
    path = tmp_path / "invoice.csv"
    pd.DataFrame([{"Description": "Paper", "Quantity": 2, "Total": 10}]).to_csv(path, index=False)
    result = process_document(path)
    assert result["document_type"] == "spreadsheet"
    assert "Paper" in result["text"]


def test_multisheet_excel_processing(tmp_path: Path):
    path = tmp_path / "invoice.xlsx"
    with pd.ExcelWriter(path) as writer:
        pd.DataFrame({"Total": [12]}).to_excel(writer, sheet_name="Summary", index=False)
        pd.DataFrame({"Qty": [1]}).to_excel(writer, sheet_name="Items", index=False)
    result = process_document(path)
    assert result["total_pages"] == 2
    assert {page["sheet"] for page in result["pages"]} == {"Summary", "Items"}


def test_empty_and_unsupported_documents_fail_cleanly(tmp_path: Path):
    empty = tmp_path / "empty.csv"
    empty.touch()
    try:
        process_document(empty)
        assert False, "empty file should fail"
    except ValueError as error:
        assert "empty" in str(error).lower()
    unsupported = tmp_path / "thing.doc"
    unsupported.write_text("not supported")
    try:
        process_document(unsupported)
        assert False, "unsupported file should fail"
    except ValueError as error:
        assert "unsupported" in str(error).lower()


def test_image_processing_uses_ocr_dispatch(tmp_path: Path):
    path = tmp_path / "sample.png"
    path.write_bytes(b"image")
    with patch("app.processors.document_processor.Image.open") as open_image, patch(
        "app.processors.document_processor._ocr_image", return_value="Invoice 123"
    ):
        image = open_image.return_value.__enter__.return_value
        image.n_frames = 1
        image.copy.return_value = image
        result = process_document(path)
    assert result["pages"][0]["text"] == "Invoice 123"


def test_invoice_validation_detects_totals_and_currency():
    result = validate_invoice({
        "invoice_number": "1", "invoice_date": "2026-12-01", "supplier_name": "S", "customer_name": "C",
        "subtotal": 10, "tax": 1, "shipping": 2, "total": 12, "currency": "US",
        "line_items": [{"description": "A", "quantity": 2, "unit_price": 5, "line_total": 8}],
    })
    types = {item["type"] for item in result["errors"] + result["warnings"]}
    assert "line_total_mismatch" in types
    assert "grand_total_mismatch" in types
    assert "unknown_currency" in types
    assert result["requires_manual_review"]


class FakeCollection:
    def __init__(self):
        self.rows = []

    def insert_one(self, row):
        self.rows.append(dict(row))

    def find_one(self, query, projection=None):
        return next((dict(row) for row in self.rows if self._matches(row, query)), None)

    def find(self, query=None, projection=None):
        return FakeCursor([dict(row) for row in self.rows if self._matches(row, query or {})])

    @staticmethod
    def _matches(row, query):
        import re
        for key, value in query.items():
            if key == "$or":
                if not any(FakeCollection._matches(row, option) for option in value):
                    return False
            elif isinstance(value, dict) and "$regex" in value:
                if not re.search(value["$regex"], str(row.get(key, "")), re.I):
                    return False
            elif isinstance(value, dict) and "$in" in value:
                if row.get(key) not in value["$in"]:
                    return False
            elif isinstance(value, dict) and "$ne" in value:
                if row.get(key) == value["$ne"]:
                    return False
            elif row.get(key) != value:
                return False
        return True

    def count_documents(self, query):
        return len(self.rows)

    def update_one(self, query, update, upsert=False):
        row = next((item for item in self.rows if self._matches(item, query)), None)
        if row is None and upsert:
            row = {**query, **update.get("$set", {})}
            self.rows.append(row)
        elif row is not None:
            row.update(update.get("$set", {}))


class FakeCursor(list):
    def sort(self, key, direction=1):
        super().sort(key=lambda row: row.get(key), reverse=direction < 0)
        return self

    def skip(self, count):
        return FakeCursor(self[count:])

    def limit(self, count):
        return FakeCursor(self[:count])


def test_upload_list_detail_search_and_correction(monkeypatch, tmp_path):
    docs, invoices, history = FakeCollection(), FakeCollection(), FakeCollection()
    monkeypatch.setattr(main, "documents_collection", docs)
    monkeypatch.setattr(main, "invoices_collection", invoices)
    monkeypatch.setattr(main, "processing_history_collection", history)
    monkeypatch.setattr(main, "database_available", lambda: True)
    monkeypatch.setattr(main, "UPLOAD_DIR", tmp_path)
    monkeypatch.setattr(main, "_process_stored_document", lambda document_id: None)
    client = TestClient(main.app)
    response = client.post("/api/documents/upload", files={"file": ("one.csv", b"Name,Total\nA,2", "text/csv")})
    assert response.status_code == 200
    document_id = response.json()["document_id"]
    docs.rows[0]["processing_status"] = "completed"
    invoices.insert_one({"document_id": document_id, "invoice_number": "INV-1", "supplier_name": "Acme", "customer_name": "Buyer"})
    assert client.get("/api/documents").json()["total"] == 1
    assert client.get(f"/api/documents/{document_id}").json()["invoice"]["invoice_number"] == "INV-1"
    assert client.get("/api/documents/search?q=Acme").json()["count"] == 1
    corrected = client.patch(f"/api/documents/{document_id}/correction", json={"invoice_number": "INV-2"})
    assert corrected.status_code == 200


def test_comparison_reports_actual_mismatches(monkeypatch):
    invoices = FakeCollection()
    invoices.insert_one({"document_id": "a", "total": 10, "currency": "USD"})
    invoices.insert_one({"document_id": "b", "total": 12, "currency": "USD"})
    monkeypatch.setattr(main, "invoices_collection", invoices)
    monkeypatch.setattr(main, "database_available", lambda: True)
    monkeypatch.setattr(main, "_history", lambda *_: None)
    report = TestClient(main.app).get("/api/documents/compare?document_a=a&document_b=b").json()["report"]
    total = next(row for row in report["mismatched_fields"] if row["field"] == "total")
    assert total["difference"] == -2
    assert report["requires_manual_review"]
