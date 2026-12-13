# Evaluation report

Run date: 2026-12-13 (local assessment date). Values below are measured results from this workspace, not estimates.

## Extraction accuracy

**NOT MEASURED.** No labeled invoice dataset is present in the repository. The synthetic performance invoice is a single functional check and cannot be used as an accuracy sample. No field-level accuracy, invoice-level accuracy, model quality, or dataset-wide success/failure rate is claimed.

### How to measure accuracy when a labeled dataset is available

1. Prepare consented, representative invoice documents and ground-truth JSONL records. Keep private source files and the labels out of Git.
2. Each line must contain the source text and expected extracted fields, for example:

   ```json
   {"text":"Invoice number INV-7. Supplier Acme. Total USD 25.00.","expected":{"invoice_number":"INV-7","supplier_name":"Acme","total":25.0,"currency":"USD"}}
   ```

3. Label all fields consistently, including explicit `null` values and line items. Record the dataset version, model name, date, and whether source text came from OCR or a digital PDF.
4. With `ai-service/.env` configured, run from the repository root:

   ```powershell
   ai-service\.venv\Scripts\python.exe ai-service\evaluate.py --dataset path\to\labeled.jsonl --use-gemini
   ```

5. Preserve the emitted JSON report. The script reports field exact-match accuracy, whole-invoice exact-match accuracy, extraction success/failure rate, mean processing time, and labeled-case validation accuracy. Its current accuracy comparison is exact equality without normalization; hand-review normalization-sensitive date/decimal cases and report the raw script value as generated. Do not run live evaluation unless paid Gemini requests are approved.

## Live 100-page FastAPI performance test

Harness: `ai-service/verify_live_pipeline.py`. It generated a synthetic digital PDF using PyMuPDF (invoice cover plus 99 supporting appendix pages), started the actual FastAPI app under Uvicorn on an ephemeral localhost port, uploaded using `POST /api/documents/upload`, polled processing status, and retrieved the saved document and invoice through the API backed by MongoDB Atlas.

| Measurement | Actual result |
|---|---:|
| PDF page count | 100 |
| PDF file size | 69,266 bytes |
| Upload through completed status | 4.168 seconds |
| Peak API process-tree RSS (50 ms sampling) | 197,349,376 bytes (188.21 MiB) |
| Processing status | `completed` |
| Saved/extracted pages | 100/100 |
| Unique appendix markers found in saved text | 99/99 |
| Extracted invoice | `PERF-100-978BB9CD` |
| Extracted supplier and total | NORTHSTAR OFFICE SUPPLIES LTD.; USD 99.00 |
| Validation | `is_valid=true`, `requires_manual_review=false` |
| Timeout, crash, memory error, incomplete extraction | None observed |

Timing begins immediately before the HTTP upload and ends when the status endpoint first reports completion. It includes upload, background processing, Gemini extraction, MongoDB writes, and status polling. It is one local synthetic run, not a throughput guarantee. RSS is sampled process-tree memory and may miss peaks between samples. The PDF has digital text; this is not a 100-page OCR benchmark.

## Live CSV and XLSX API checks

Both files were sent in the same `POST /api/documents/upload-multiple` request during the live harness run. Both reached `completed`; details were then retrieved from the API.

| Format | Final status | Stored extracted content |
|---|---|---|
| CSV | `completed` | Text present; 1 table parsed |
| XLSX | `completed` | Text present; 2 sheets parsed |

Per-file processing durations and spreadsheet extraction accuracy were not measured. These are successful integration checks, not an accuracy evaluation.

## Other live checks

- MongoDB Atlas ping: passed; the uploaded document and invoice were retrieved after processing.
- Gemini minimal generation request: passed.
- Tesseract OCR on a generated image: passed.
- Live AI Chat request using the uploaded invoice: passed in 1.335 seconds and returned a source citation.
- Next.js production-server smoke request: HTTP 200; rendered page contained the document-chat UI marker.

## Reproduction

With `ai-service/.env`, Python dependencies, Atlas access, and Gemini access configured:

```powershell
Push-Location ai-service
$env:PYTHONDONTWRITEBYTECODE='1'
.\.venv\Scripts\python.exe verify_live_pipeline.py
Pop-Location
```

The harness creates its source PDF in a temporary directory and removes that temporary input. The API upload intentionally persists a synthetic document in MongoDB and the configured `storage/uploads`, as a regular upload does. Do not delete those records as part of a rerun unless you have confirmed the exact synthetic IDs and intend to remove only those test records.

## Not tested

- A 1,000-page stress test was not performed.
- Large scanned-PDF OCR performance was not measured; Tesseract was checked separately on a generated image.
- Results apply to one local Windows run, its current network/services, and this small digital PDF. They do not establish production capacity.
