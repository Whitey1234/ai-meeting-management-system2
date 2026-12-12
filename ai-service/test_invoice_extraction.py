import json
from types import SimpleNamespace

from app.extraction import invoice_extractor


def test_invoice_extraction_is_structured_and_does_not_guess(monkeypatch):
    expected = {
        "invoice_number": "INV-SCAN-2026-208", "invoice_date": "2026-12-12",
        "supplier_name": "NORTHSTAR OFFICE SUPPLIES LTD.", "customer_name": "Delta Trading House",
        "subtotal": 6000, "tax": 300, "shipping": 160, "total": 6460,
        "currency": "BDT", "line_items": [],
    }
    calls = []
    def fake_generate_content(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(text=json.dumps(expected))
    fake_client = SimpleNamespace(models=SimpleNamespace(generate_content=fake_generate_content))
    monkeypatch.setattr(invoice_extractor, "client", fake_client)

    sample_text = "NORTHSTAR OFFICE SUPPLIES LTD. Invoice INV-SCAN-2026-208 Bill To Delta Trading House. Total BDT 6460."
    result = invoice_extractor.extract_invoice(sample_text)

    assert result == expected
    assert calls and calls[0]["config"]["response_mime_type"] == "application/json"


def test_invoice_extraction_does_not_call_gemini_for_empty_text(monkeypatch):
    monkeypatch.setattr(invoice_extractor, "client", None)
    assert invoice_extractor.extract_invoice("")["invoice_number"] is None
