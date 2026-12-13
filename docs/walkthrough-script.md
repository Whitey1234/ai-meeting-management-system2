# 3–5 minute submission walkthrough

No recording is included in this repository. Use the checklist below when recording.

## Demo preparation

1. In `ai-service/.env`, confirm MongoDB Atlas and Gemini are configured. Do not show this file, credentials, or terminal output in the recording.
2. Start FastAPI from the repo root in PowerShell window 1:

   ```powershell
   ai-service\.venv\Scripts\Activate.ps1
   uvicorn app.main:app --reload --app-dir ai-service --host 127.0.0.1 --port 8000
   ```

3. Start the dashboard in PowerShell window 2 with `npm.cmd run dev`; open `http://localhost:3000`.
4. Prepare two non-sensitive synthetic PDFs: a normal invoice and a second invoice whose printed line calculations contain a real, known total mismatch (for example, subtotal 100 + tax 5 + shipping 0, while printed total is 106). Use the document’s printed values as the correction source. Do not edit extracted values just to manufacture a pass.
5. Keep the browser at 100% zoom, hide bookmarks/notifications, and close unrelated tabs. Confirm both uploads complete before recording.

## Recording sequence (about 4 minutes)

### 0:00–0:25 — Dashboard

Show the overview cards and recent document list. Say: “LedgerLens processes business documents and shows their extraction and review status. This screen is connected to the FastAPI service.”

### 0:25–1:05 — Upload and extraction

1. Click **Upload documents**.
2. Browse to the normal synthetic invoice PDF (or drag it into the drop zone).
3. Point to the new row and show its queued/processing status changing to **Completed**.
4. Click the row. Show invoice number/date, supplier/customer, totals, line items, and extracted text. Say the values come from the uploaded source and Gemini extraction.

### 1:05–2:15 — Validation and manual correction

1. Return to the list and upload the known-mismatch synthetic invoice.
2. Open its row after processing. Show the validation finding for the mismatched total and the review status. Explain the discrepancy using the printed subtotal, tax, shipping, and total.
3. In the invoice form, change **Total** to the amount supported by the source document (for the example above, 105.00), then click **Save corrections**.
4. Show the revalidated result and confirmation message. If Gemini did not extract the known values or validation did not flag the discrepancy, state that the demo case did not behave as expected; do not claim this step passed.

### 2:15–2:50 — Search

1. Return to **Recent documents**.
2. Enter the normal invoice’s exact invoice number or supplier in the search field and click **Search**.
3. Show the matching row, then open it again to demonstrate detail retrieval.

### 2:50–3:35 — AI Chat

1. Open **Ask your documents**.
2. Check the completed normal invoice in **Select source documents**.
3. Ask: “What is the invoice number and grand total?” and click **Ask AI** (or press Enter).
4. Show the answer and its source filename citation. Say that chat is grounded in selected documents and important values should still be verified against the source.

Only show a live answer if the request succeeds. If Gemini is unavailable, say the live chat is unavailable; do not substitute a mock answer.

### 3:35–4:00 — Close

Say: “The project also compares extracted invoice fields. A live API test processed a synthetic 100-page PDF; the measured page count, timing, memory sample, and limitations are documented in `docs/evaluation.md`. Accuracy remains unmeasured because no labeled dataset was supplied.”

## Screen-recording checklist

- [ ] Use only synthetic or explicitly approved documents.
- [ ] No `.env`, API key, database URI, private file path, or terminal credential is visible.
- [ ] Both uploads finish before ending the recording.
- [ ] The correction matches the printed document and validation is shown after saving.
- [ ] Search result and AI source citation are visible.
- [ ] No mocked output is presented as a live response.
- [ ] Review playback and audio; save in the institution’s required format/location.
- [ ] Submit the recording separately if required. This checklist is not itself a recording.
