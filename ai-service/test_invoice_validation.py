from app.validation.invoice_validator import validate_invoice


def test_invoice_validation_accepts_consistent_totals():
    invoice = {
        "invoice_number": "INV-1", "invoice_date": "2026-12-12", "supplier_name": "Northstar",
        "customer_name": "Delta", "subtotal": 6000, "tax": 300, "shipping": 160,
        "total": 6460, "currency": "BDT",
        "line_items": [{"description": "Paper", "quantity": 2, "unit_price": 3000, "line_total": 6000}],
    }
    result = validate_invoice(invoice)
    assert result["is_valid"] is True
    assert result["errors"] == []


def test_invoice_validation_flags_line_and_grand_total_mismatches():
    invoice = {
        "invoice_number": "INV-2", "invoice_date": "2026-12-12", "supplier_name": "Northstar",
        "customer_name": "Delta", "subtotal": 50, "tax": 5, "shipping": 0,
        "total": 54, "currency": "BDT",
        "line_items": [{"description": "Paper", "quantity": 2, "unit_price": 25, "line_total": 45}],
    }
    result = validate_invoice(invoice)
    types = {error["type"] for error in result["errors"]}
    assert {"line_total_mismatch", "subtotal_mismatch", "grand_total_mismatch"} <= types
    assert result["requires_manual_review"] is True
