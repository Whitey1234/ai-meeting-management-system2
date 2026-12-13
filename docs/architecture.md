# Architecture

```mermaid
flowchart LR
  Browser[Next.js dashboard and document chat] -->|REST + polling| API[FastAPI]
  API -->|safe uploads| Files[storage/uploads]
  API -->|OCR + parsing| Processor[PyMuPDF / Tesseract / Pandas]
  Processor -->|invoice extraction| Gemini[Google Gemini]
  API -->|selected source context for chat| Gemini
  API -->|documents, invoices, history| Mongo[(MongoDB Atlas)]
  API -. optional queue .-> Redis[(Managed Redis)]
  Redis -. BullMQ jobs .-> Worker[Node.js worker]
  Worker -->|internal process request| API
```

The implemented default is FastAPI background processing, which works without Redis. Set `REDIS_URL` to enable the BullMQ worker flow; the API stores files and the worker submits a protected internal processing request. MongoDB and Gemini credentials are required for persistent, AI-backed runs. The API starts without MongoDB so `/health` remains useful, while persistence routes clearly return HTTP 503.

Processing stages: bounded upload -> extension validation -> format-specific text extraction -> schema-constrained invoice extraction -> validation and duplicate lookup -> persistence and history. Document chat supplies Gemini with only selected completed documents and returns source filenames. Failures are stored per document and do not abort other entries in a batch.
