
import json

from app.extraction.invoice_extractor import extract_invoice
from app.validation.invoice_validator import validate_invoice


sample_ocr_text = """
NORTHSTAR OFFICE SUPPLIES LTD.
Invoice Number: INV-SCAN-2026-208
Invoice Date: 12 December 2026
Bill To: Delta Trading House
Currency: BOT

Wireless Mouse 3 850.00 2,550.00
USB Keyboard 2 1,200.00 2,400.00
Laptop Sleeve 1 1050.00 1,050.00

Subtotal: BDT 6,000.00
VAT (5%): BDT 300.00
Shipping: BDT 160.00
Grand Total: BDT 6,450.00
"""

invoice = extract_invoice(sample_ocr_text)
validation = validate_invoice(invoice)

result = {
    "invoice": invoice,
    "validation": validation
}

print(json.dumps(result, indent=2, ensure_ascii=False))
