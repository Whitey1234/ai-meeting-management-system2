# Evaluation report

## Accuracy

**NOT MEASURED.** No labeled invoice dataset is present in the repository. The synthetic performance invoice below is one pipeline check, not an accuracy dataset. No field-level accuracy, invoice-level accuracy, or statistical success/failure rates are claimed.

## Live 100-page API pipeline measurement

Run date: 2026-12-13 (local assessment date). Test harness: `ai-service/verify_live_pipeline.py`. It generated a synthetic digital PDF with PyMuPDF (invoice cover plus 99 supporting appendix pages), started the actual FastAPI app under Uvicorn on an ephemeral localhost port, uploaded through `POST /api/documents/upload`, then polled the status endpoint and retrieved the persisted document and invoice from MongoDB through the normal details API.

| Measurement | Actual result |
|---|---:|
| PDF page count | 100 |
| PDF size | 69,266 bytes |
| Upload through completed-processing time | 4.168 seconds |
| Peak API process-tree RSS, sampled every 50 ms | 197,349,376 bytes (188.21 MiB) |
| Final processing status | `completed` |
| Pages persisted / extracted | 100 / 100 |
| Page 2–100 unique markers found in saved extracted text | Yes, all 99 |
| Invoice number extracted | `PERF-100-978BB9CD` |
| Supplier / total / currency | NORTHSTAR OFFICE SUPPLIES LTD. / USD 99.00 / USD |
| Validation `is_valid` / manual review | true / false |
| Timeout, crash, memory error, incomplete pages | None observed |

The timing starts immediately before the HTTP upload and ends when the status endpoint first reports completion. It includes upload, background processing, Gemini extraction, MongoDB writes, and polling delay; it is a single synthetic run, not a throughput benchmark. Memory is sampled process-tree RSS and can miss short peaks between samples. The PDF used digital text, so this does not measure 100-page OCR cost.

The same live run also exercised `POST /api/documents/upload-multiple`: CSV completed with extracted text and one table, and XLSX completed with extracted text and two sheets. Live `POST /api/chat` returned successfully in 1.335 seconds and cited the uploaded source document.

MongoDB Atlas ping, a minimal Gemini generation request, and Tesseract OCR of a generated image each passed. Secrets and request credentials were not included in command output or this report.

## Reproduction

With the configured `ai-service/.env`, installed dependencies, and network access to MongoDB Atlas and Gemini:

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
ai-service\.venv\Scripts\python.exe ai-service\verify_live_pipeline.py
```

The harness leaves synthetic uploaded records/files in the configured MongoDB and `storage/uploads`, as normal API uploads do. It creates and cleans its source PDF in a temporary directory.

## Larger load and limitations

- A 1,000-page run was not attempted; only the required 100-page case was measured.
- No scanned 100-page performance run was made; Tesseract was verified separately on a generated image.
- Results apply only to this local Windows host, current network, current Gemini model/configuration, and a small digital PDF. They should not be generalized to production workloads.
- Labeled extraction accuracy remains NOT MEASURED until a representative ground-truth dataset is supplied.
