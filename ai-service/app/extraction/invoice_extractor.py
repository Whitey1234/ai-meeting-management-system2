
import os
import json

from dotenv import load_dotenv
from google import genai

from app.schemas.invoice import InvoiceExtraction


load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError("GEMINI_API_KEY not found in environment")


client = genai.Client(api_key=api_key)


def extract_invoice(ocr_text: str) -> dict:
    if not ocr_text or not ocr_text.strip():
        raise ValueError("OCR text is empty")

    prompt = f"""
You are an invoice data extraction system.

Extract invoice information from the provided OCR text.

Rules:
1. Never invent missing values.
2. Use null when a value is missing or uncertain.
3. Extract all available line items.
4. Keep monetary values numeric without currency symbols.
5. Do not correct OCR mistakes by guessing.
6. Return only valid JSON matching this structure:

{{
    "invoice_number": null,
    "invoice_date": null,
    "supplier_name": null,
    "customer_name": null,
    "subtotal": null,
    "tax": null,
    "shipping": null,
    "total": null,
    "currency": null,
    "line_items": [
        {{
            "description": null,
            "quantity": null,
            "unit_price": null,
            "line_total": null
        }}
    ]
}}

OCR TEXT:
{ocr_text}
"""

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config={
            "response_mime_type": "application/json",
            "response_schema": InvoiceExtraction
        }
    )

    extracted_data = json.loads(response.text)

    validated_data = InvoiceExtraction.model_validate(extracted_data)

    return validated_data.model_dump()
