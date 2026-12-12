
from decimal import Decimal, InvalidOperation
import re


def to_decimal(value):
    if value is None:
        return None

    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def validate_invoice(invoice: dict) -> dict:
    errors = []
    warnings = []

    # 1. Required field validation
    required_fields = [
        "invoice_number",
        "invoice_date",
        "supplier_name",
        "customer_name",
        "subtotal",
        "tax",
        "total",
        "currency",
    ]

    for field in required_fields:
        if invoice.get(field) is None or invoice.get(field) == "":
            errors.append({
                "field": field,
                "type": "missing_field",
                "message": f"{field} is missing"
            })

    # 2. Numeric validation
    numeric_fields = ["subtotal", "tax", "shipping", "total"]

    for field in numeric_fields:
        value = invoice.get(field)

        if value is not None:
            number = to_decimal(value)

            if number is None:
                errors.append({
                    "field": field,
                    "type": "invalid_number",
                    "message": f"{field} is not a valid number"
                })
            elif number < 0:
                errors.append({
                    "field": field,
                    "type": "negative_value",
                    "message": f"{field} cannot be negative"
                })

    # 3. Line item validation
    line_items = invoice.get("line_items", [])
    calculated_subtotal = Decimal("0")
    can_calculate_subtotal = bool(line_items)

    for index, item in enumerate(line_items):
        if not isinstance(item, dict):
            errors.append({"field": f"line_items[{index}]", "type": "invalid_line_item", "message": "Line item must be an object"})
            continue
        quantity = to_decimal(item.get("quantity"))
        unit_price = to_decimal(item.get("unit_price"))
        line_total = to_decimal(item.get("line_total"))

        for name, value in (("quantity", quantity), ("unit_price", unit_price), ("line_total", line_total)):
            if item.get(name) is not None and value is None:
                errors.append({"field": f"line_items[{index}].{name}", "type": "invalid_number", "message": f"{name} must be numeric"})
            elif value is not None and value < 0:
                errors.append({"field": f"line_items[{index}].{name}", "type": "negative_value", "message": f"{name} cannot be negative"})

        if quantity is None or unit_price is None:
            can_calculate_subtotal = False
            warnings.append({
                "field": f"line_items[{index}]",
                "type": "incomplete_line_item",
                "message": "Quantity or unit price is missing"
            })
            continue

        expected_line_total = quantity * unit_price

        if line_total is not None:
            if abs(expected_line_total - line_total) > Decimal("0.01"):
                errors.append({
                    "field": f"line_items[{index}].line_total",
                    "type": "line_total_mismatch",
                    "message": "Quantity multiplied by unit price does not match line total"
                })

            calculated_subtotal += line_total
        else:
            calculated_subtotal += expected_line_total

    # 4. Subtotal validation
    subtotal = to_decimal(invoice.get("subtotal"))

    if subtotal is not None and can_calculate_subtotal:
        if abs(calculated_subtotal - subtotal) > Decimal("0.01"):
            errors.append({
                "field": "subtotal",
                "type": "subtotal_mismatch",
                "message": "Line item totals do not match invoice subtotal"
            })

    # 5. Grand total validation
    subtotal = to_decimal(invoice.get("subtotal"))
    tax = to_decimal(invoice.get("tax"))
    shipping = to_decimal(invoice.get("shipping")) or Decimal("0")
    total = to_decimal(invoice.get("total"))

    if subtotal is not None and tax is not None and total is not None:
        expected_total = subtotal + tax + shipping

        if abs(expected_total - total) > Decimal("0.01"):
            errors.append({
                "field": "total",
                "type": "grand_total_mismatch",
                "message": (
                    f"Expected {expected_total}, "
                    f"but extracted total is {total}"
                )
            })

    # 6. Currency warning
    currency = invoice.get("currency")

    if currency and (not isinstance(currency, str) or not re.fullmatch(r"[A-Za-z]{3}", currency.strip())):
        warnings.append({
            "field": "currency",
            "type": "unknown_currency",
            "message": f"Unrecognized currency code: {currency}"
        })
    elif currency:
        normalized = currency.strip().upper()
        if normalized not in {"BDT", "USD", "EUR", "GBP", "INR", "JPY", "CAD", "AUD", "CNY", "CHF", "SGD", "AED", "SAR", "PKR", "NPR"}:
            warnings.append({"field": "currency", "type": "unknown_currency", "message": f"Currency code {normalized} is syntactically valid but not in the common-code list"})

    requires_manual_review = bool(errors or warnings)

    return {
        "is_valid": not errors,
        "requires_manual_review": requires_manual_review,
        "errors": errors,
        "warnings": warnings
    }
