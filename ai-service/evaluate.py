"""Evaluate extraction against labeled JSONL without paid calls by default."""
import argparse
import json
import time
from pathlib import Path

from app.extraction.invoice_extractor import extract_invoice
from app.validation.invoice_validator import validate_invoice


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--use-gemini", action="store_true", help="Use live Gemini (paid/networked)")
    args = parser.parse_args()
    if not args.dataset.is_file():
        parser.error("dataset path does not exist")
    if not args.use_gemini:
        parser.error("No local deterministic extractor is configured. Pass --use-gemini to measure live extraction, or implement an extractor fixture for your dataset.")
    total_fields = matched_fields = invoice_matches = successful = failed = validation_checks = validation_correct = 0
    latencies = []
    with args.dataset.open(encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                continue
            row = json.loads(line)
            started = time.perf_counter()
            try:
                extracted = extract_invoice(row["text"])
                latencies.append(time.perf_counter() - started)
                successful += 1
                expected = row["expected"]
                comparable = {key: value for key, value in expected.items() if key != "validation"}
                total_fields += len(comparable)
                matched_fields += sum(extracted.get(key) == value for key, value in comparable.items())
                invoice_matches += int(all(extracted.get(key) == value for key, value in comparable.items()))
                if "validation" in row:
                    validation_checks += 1
                    validation_correct += int(validate_invoice(extracted)["is_valid"] == row["validation"]["is_valid"])
            except Exception as error:
                failed += 1
                print(f"Extraction failed for row {successful + failed}: {type(error).__name__}")
    count = successful + failed
    report = {
        "documents": count, "successes": successful, "failures": failed,
        "success_rate": successful / count if count else None,
        "failure_rate": failed / count if count else None,
        "field_level_accuracy": matched_fields / total_fields if total_fields else None,
        "invoice_level_accuracy": invoice_matches / successful if successful else None,
        "mean_processing_seconds": sum(latencies) / len(latencies) if latencies else None,
        "validation_detection_accuracy": validation_correct / validation_checks if validation_checks else None,
        "validation_labeled_cases": validation_checks,
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
