import json
from types import SimpleNamespace

from app.extraction import invoice_extractor


def test_gemini_client_is_mocked_and_no_network_call_is_made(monkeypatch):
    calls = []
    response = SimpleNamespace(text=json.dumps({"invoice_number": "MOCK-1", "line_items": []}))
    fake_client = SimpleNamespace(models=SimpleNamespace(generate_content=lambda **kwargs: calls.append(kwargs) or response))
    monkeypatch.setattr(invoice_extractor, "client", fake_client)
    result = invoice_extractor.extract_invoice("Invoice MOCK-1 total not shown")
    assert result["invoice_number"] == "MOCK-1"
    assert len(calls) == 1
