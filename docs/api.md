# API reference

Base URL: `http://localhost:8000`. JSON errors use FastAPI's `detail` field.

| Method and path | Purpose |
|---|---|
| `POST /api/documents/upload` | Upload one supported file as multipart field `file`; returns document ID and queued status. |
| `POST /api/documents/upload-multiple` | Upload multiple files as repeated multipart field `files`; each result succeeds or fails independently. |
| `GET /api/documents?limit=20&skip=0` | List metadata and invoice number/supplier summaries. |
| `GET /api/documents/search?q=...` | Keyword search in invoice number, supplier, and customer. |
| `GET /api/documents/compare?document_a=...&document_b=...` | Compare actual extracted invoice fields, with amount deltas and review flag. |
| `GET /api/documents/{id}/status` | Read current processing status. |
| `GET /api/documents/{id}/history` | Read processing and correction history. |
| `GET /api/documents/{id}` | Read metadata, extracted text, invoice, and validation. |
| `PATCH /api/documents/{id}/correction` | Submit JSON with invoice fields to correct; returns updated validation. |
| `POST /api/documents/{id}/reprocess` | Queue an idempotent retry unless already queued or processing. |
| `POST /api/chat` | Ask a question grounded in 1–5 completed documents. JSON body: `{"question":"What is the total?","document_ids":["..."],"history":[{"role":"user","content":"..."}]}`. Returns an answer and source filenames. Requires `GEMINI_API_KEY`. |
| `GET /health` | API health and storage availability. |

Uploads are limited to `MAX_UPLOAD_MB` (default 25 MB). Supported suffixes: PDF, JPG, JPEG, PNG, TIF, TIFF, XLSX, XLS, and CSV. The legacy `POST /api/documents/pdf` remains available for existing PDF clients.
