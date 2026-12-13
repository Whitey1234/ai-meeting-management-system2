# Automated test results

## Environment

- Interpreter: Python 3.14.4 from the existing `ai-service/.venv`.
- Pytest: 9.2.0 installed into that same environment; no new virtual environment was created.
- Verified imports: FastAPI, HTTPX, PyMuPDF, pytesseract, OpenCV (`cv2`), Pillow, Pandas, openpyxl, xlrd, xlwt, google-genai, Pydantic, PyMongo, and pytest.
- `pip check`: no broken requirements.
- Gemini and MongoDB are mocked for tests. No paid Gemini calls or database network operations were made.

## Final run

Command:

```powershell
ai-service\.venv\Scripts\python.exe -m pytest -q
```

Final run after chat coverage: **26 passed, 0 failed, 0 skipped**. Runtime: 16.61 seconds. Pytest reported two dependency deprecation warnings (PyMuPDF's legacy `fitz` import and Pandas' `xlrd` engine warning); neither caused a test failure.

`pytest --collect-only -q` collected 26 tests across the four legacy `ai-service/test_*.py` files and `ai-service/tests/test_document_intelligence.py`.

## Coverage executed

- Digital PDF text extraction and scanned PDF OCR (Tesseract response mocked).
- Image OCR dispatch and real OpenCV preprocessing with the Tesseract call mocked.
- CSV, XLSX with multiple sheets, and legacy XLS parsing.
- Empty, unsupported, corrupted PDF, image, and spreadsheet inputs.
- Gemini extraction with mocked SDK responses, empty-text call avoidance, and Pydantic schema rejection.
- Required invoice fields, arithmetic consistency, negative/invalid amount behavior, and duplicate invoice review flagging.
- FastAPI single and multiple uploads, batch isolation, listing, detail, keyword search, correction, status, history, reprocessing, and document comparison through `TestClient` with mocked collections.
- Document chat API grounding, selected-source filtering, processing/configuration errors, and mocked Gemini prompt/client behavior.
- Offline-safe MongoDB initialization behavior.

## Live integration follow-up

On 2026-12-13, a live 100-page PDF was uploaded through the running FastAPI HTTP endpoint. All 100 pages and all 99 appendix markers were retrieved from the saved document; processing completed with an extracted invoice and valid calculation checks. The run also completed CSV and two-sheet XLSX API uploads and a live document-chat request with a source citation. Exact performance and extracted values are recorded in `docs/evaluation.md`.

Live MongoDB Atlas ping, one minimal Gemini generation request, and a real Tesseract OCR request on a generated image passed. The built Next.js server returned HTTP 200 and its rendered page contained the document-chat UI marker. These live checks are separate from the mocked pytest run.

## Earlier verification errors and fixes

- Initial root-level pytest collection failed with `ModuleNotFoundError: No module named 'app.processors'`. Added root `pytest.ini` with `pythonpath = ai-service` and configured discovery to include the legacy Python test modules.
- A direct test run from `ai-service` reached real MongoDB initialization through an incomplete test mock and stalled on Atlas DNS. That run was interrupted; API tests now mark the database as initialized while using fake collections, so they do not contact Atlas.
- The first test suite run skipped the XLS fixture because `xlwt` was absent. Installed `xlwt` into the existing venv and declared it in `ai-service/requirements.txt`; the final suite tests actual `.xls` parsing without skips.
- Four legacy files were executable scripts that made live Gemini/MongoDB calls at module import. Converted them to pytest functions with mocked Gemini and offline MongoDB behavior; the final run made no paid or external service calls.

## Limitations

- Automated OCR, MongoDB, and Gemini tests remain mocked; the live checks above are point-in-time integrations, not broad reliability tests.
- A 1,000-page PDF stress test and labeled extraction-accuracy evaluation were not performed.
