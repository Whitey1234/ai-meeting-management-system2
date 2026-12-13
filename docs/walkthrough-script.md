# 3–5 minute submission walkthrough

## Before recording

1. Confirm `ai-service/.env` has valid MongoDB Atlas and Gemini settings; never show the file or terminal environment.
2. Start FastAPI and the dashboard in separate PowerShell windows using the README commands. Keep terminal windows out of the recording after startup.
3. Open `http://localhost:3000`. Use a non-sensitive sample invoice. Keep this synthetic 100-page benchmark out of the UI demo unless you specifically want to show the measured performance case.
4. Confirm the document is fully processed before recording the detail and chat sections.

## Talk track (about 4 minutes)

### 0:00–0:30 — Dashboard

“This is LedgerLens, a document intelligence dashboard. It summarizes uploaded, completed, failed, and review-required documents. The dashboard reads from the FastAPI service and updates the list as processing completes.”

### 0:30–1:15 — Upload and processing

“I’ll upload this sample invoice. The API stores it safely and starts background processing. The pipeline extracts digital PDF text or uses OCR for scans, parses supported spreadsheet files, then submits the source text to Gemini for structured invoice extraction.”

Show the newly uploaded row and its processing status, then wait until it reaches Completed.

### 1:15–2:15 — Extracted invoice and validation

“Here are the extracted invoice number, date, supplier, customer, currency, totals, and line items. Validation checks missing fields and arithmetic. When it finds uncertainty, a mismatch, or a duplicate, it marks the record for manual review. Corrections can be saved and are revalidated.”

Show validation findings if this sample has any. Do not manufacture an error for the demo; if the clean sample has none, explain that the status is clear and point to a test fixture/report for mismatch coverage.

### 2:15–2:50 — Search and history

“I can search by invoice number, supplier, or customer, open a document, inspect its extracted text, and review its processing history. Failed records can be reprocessed.”

### 2:50–3:35 — AI chat

“The assistant answers only from selected, completed documents. I’ll select this invoice and ask for its invoice number and grand total. The answer identifies its source document. Chat responses are AI-generated, so important values should still be checked against the source.”

Only show this live section if Gemini is configured and the request succeeds. Otherwise state that chat is implemented but live AI access is unavailable; do not present a mock response as a live result.

### 3:35–4:00 — Comparison and measured verification

“The comparison view reports matching, mismatched, and missing extracted fields. For scale, the live API pipeline processed a synthetic 100-page digital PDF; the exact page count, timing, memory sample, and limitations are in the evaluation report. This was one local run, not a production throughput claim.”

## Submission reminder

Record the walkthrough using the institution's accepted screen-recording method, review the file, and submit it with the repository. The script is preparation only; no recording is included in the repository.
