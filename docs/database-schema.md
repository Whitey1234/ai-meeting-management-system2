# Database schema

MongoDB database defaults to `ai_document_intelligence` and uses three collections.

- `documents`: `document_id` (unique), original filename, stored filename (internal only), extension, size, created/processed timestamps, page count, processing status/error, extracted text object, and manual-review flag.
- `invoices`: `document_id` (unique), extracted invoice fields and line items, validation report, duplicate flag, and update timestamp.
- `processing_history`: document ID, timestamp, status/action, correction payloads, validation snapshot, and comparison report where applicable.

The API omits internal storage filenames and paths from ordinary document responses. Existing MongoDB collections are never dropped. Keyword search checks invoice number, supplier, and customer with escaped case-insensitive regular expressions. Atlas Vector Search is not implemented or claimed; a future semantic feature requires an embedding pipeline plus an Atlas Search index over stored embeddings and a verified query path.

Chat messages are currently held in dashboard session state and are not written to a MongoDB collection. The chat API only uses explicitly selected completed documents for its request context.
