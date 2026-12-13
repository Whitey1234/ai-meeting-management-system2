"""Live API verification harness for assessment readiness (uses configured services)."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import fitz
import pandas as pd
import psutil


ROOT = Path(__file__).resolve().parent
POLL_INTERVAL = 0.2
PROCESSING_TIMEOUT = 900


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def api_request(url, method="GET", body=None, headers=None, timeout=60):
    request = Request(url, data=body, headers=headers or {}, method=method)
    with urlopen(request, timeout=timeout) as response:
        data = response.read()
        return response.status, json.loads(data) if data else None


def multipart_file(field, filename, content, content_type):
    boundary = f"----ledgerlens-{uuid.uuid4().hex}"
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{field}\"; filename=\"{filename}\"\r\n"
            f"Content-Type: {content_type}\r\n\r\n").encode() + content + f"\r\n--{boundary}--\r\n".encode()
    return body, {"Content-Type": f"multipart/form-data; boundary={boundary}"}


def multipart_files(entries):
    boundary = f"----ledgerlens-{uuid.uuid4().hex}"
    chunks = []
    for field, filename, content, content_type in entries:
        chunks.extend([
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{field}\"; filename=\"{filename}\"\r\n".encode(),
            f"Content-Type: {content_type}\r\n\r\n".encode(), content, b"\r\n",
        ])
    chunks.append(f"--{boundary}--\r\n".encode())
    return b"".join(chunks), {"Content-Type": f"multipart/form-data; boundary={boundary}"}


def wait_for_document(base, document_id, timeout=PROCESSING_TIMEOUT):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        _, status = api_request(f"{base}/api/documents/{document_id}/status", timeout=15)
        if status["processing_status"] in {"completed", "failed"}:
            return status
        time.sleep(POLL_INTERVAL)
    raise TimeoutError(f"Document {document_id} did not finish within {timeout} seconds")


def make_pdf(path, page_count=100, invoice_number="PERF-100-20261213"):
    document = fitz.open()
    for page_number in range(1, page_count + 1):
        page = document.new_page(width=612, height=792)
        if page_number == 1:
            text = f"""NORTHSTAR OFFICE SUPPLIES LTD.
INVOICE
Invoice Number: {invoice_number}
Invoice Date: December 13, 2026
Bill To: LedgerLens Performance Test Customer
Currency: USD

Description                 Quantity   Unit Price   Line Total
Annual document processing       1       99.00        99.00

Subtotal: USD 99.00
Tax: USD 0.00
Shipping: USD 0.00
Grand Total: USD 99.00

Supporting appendix follows on pages 2-100."""
        else:
            text = (f"NORTHSTAR OFFICE SUPPLIES LTD. - Invoice {invoice_number} Appendix\n"
                    f"Supporting attachment page {page_number} of {page_count}\n"
                    f"Reference: {invoice_number} | Batch: PERF-2026-12\n"
                    f"This page contains synthetic supporting reconciliation notes for the invoice.\n"
                    f"Record {page_number:03d}: document processing service, USD 0.00 additional charge.\n"
                    f"No changes to the invoice subtotal, tax, shipping, or total are recorded here.\n"
                    f"Verification marker: API-PAGE-{page_number:03d}-END")
        page.insert_textbox(fitz.Rect(48, 48, 564, 744), text, fontsize=11, fontname="helv", lineheight=1.4)
    document.set_metadata({"title": "Synthetic 100-page API performance invoice", "author": "Assessment performance test"})
    document.save(path, garbage=4, deflate=True)
    document.close()


def await_health(base, process, timeout=45):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("FastAPI process exited during startup")
        try:
            _, health = api_request(f"{base}/health", timeout=2)
            if health.get("status") == "healthy":
                return
        except (OSError, URLError, HTTPError, ValueError):
            time.sleep(0.25)
    raise TimeoutError("FastAPI health endpoint did not become ready")


def main():
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    peak_rss = 0
    stop_sampling = threading.Event()
    with tempfile.TemporaryDirectory(prefix="ledgerlens-live-") as temp_dir:
        temp = Path(temp_dir)
        pdf_path = temp / "invoice_100_pages.pdf"
        invoice_number = f"PERF-100-{uuid.uuid4().hex[:8].upper()}"
        make_pdf(pdf_path, invoice_number=invoice_number)
        pdf_bytes = pdf_path.read_bytes()
        process_env = os.environ.copy()
        process_env["PYTHONDONTWRITEBYTECODE"] = "1"
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
            cwd=ROOT, env=process_env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            await_health(base, server)
            api_process = psutil.Process(server.pid)

            def sample_memory():
                nonlocal peak_rss
                while not stop_sampling.is_set():
                    try:
                        processes = [api_process, *api_process.children(recursive=True)]
                        sample = sum(proc.memory_info().rss for proc in processes if proc.is_running())
                        peak_rss = max(peak_rss, sample)
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass
                    time.sleep(0.05)

            sampler = threading.Thread(target=sample_memory, daemon=True)
            sampler.start()

            # 100-page PDF through the network upload API, background processor, DB, Gemini and validation.
            body, headers = multipart_file("file", "invoice_100_pages.pdf", pdf_bytes, "application/pdf")
            started = time.perf_counter()
            _, uploaded = api_request(f"{base}/api/documents/upload", "POST", body, headers, timeout=60)
            document_id = uploaded["document_id"]
            status = wait_for_document(base, document_id)
            elapsed = time.perf_counter() - started
            _, details = api_request(f"{base}/api/documents/{document_id}")
            doc, invoice = details["document"], details.get("invoice") or {}
            extracted = doc.get("extracted_text") or {}
            pages = extracted.get("pages") or []
            page_count_ok = doc.get("total_pages") == 100 and extracted.get("total_pages") == 100 and len(pages) == 100
            all_markers = all(f"API-PAGE-{number:03d}-END" in pages[number - 1].get("text", "") for number in range(2, 101))
            validation = invoice.get("validation") or {}
            invoice_ok = (invoice.get("invoice_number") == invoice_number
                          and validation.get("is_valid") is True
                          and validation.get("requires_manual_review") is False)

            # Exercise spreadsheet parsing through actual API uploads too.
            csv_bytes = b"Description,Quantity,Unit Price,Line Total\nTest service,1,25.00,25.00\nSubtotal,25.00,,\nTax,0.00,,\nTotal,25.00,,\n"
            xlsx_path = temp / "invoice.xlsx"
            with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
                pd.DataFrame({"Description": ["Test service"], "Quantity": [1], "Unit Price": [25], "Line Total": [25]}).to_excel(writer, sheet_name="Items", index=False)
                pd.DataFrame({"Subtotal": [25], "Tax": [0], "Total": [25]}).to_excel(writer, sheet_name="Summary", index=False)
            batch_body, batch_headers = multipart_files([
                ("files", "live_check.csv", csv_bytes, "text/csv"),
                ("files", "live_check.xlsx", xlsx_path.read_bytes(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
            ])
            _, batch = api_request(f"{base}/api/documents/upload-multiple", "POST", batch_body, batch_headers, timeout=60)
            spreadsheet_results = []
            for result in batch.get("results", []):
                if result.get("success"):
                    final = wait_for_document(base, result["document_id"])
                    _, spreadsheet_detail = api_request(f"{base}/api/documents/{result['document_id']}")
                    extracted_spreadsheet = spreadsheet_detail["document"].get("extracted_text") or {}
                    spreadsheet_results.append({"filename": result["original_filename"], "status": final["processing_status"],
                                                "extracted_sheet_or_table_count": extracted_spreadsheet.get("total_pages"),
                                                "extracted_text_present": bool(extracted_spreadsheet.get("text"))})
                else:
                    spreadsheet_results.append({"filename": result.get("filename"), "status": "upload_failed"})

            # Live chat uses this uploaded and completed invoice.
            chat_result = {"status": "not_attempted"}
            if status["processing_status"] == "completed" and invoice_ok:
                chat_started = time.perf_counter()
                chat_body = json.dumps({"question": "What is the invoice number and grand total?", "document_ids": [document_id]}).encode()
                try:
                    _, chat = api_request(f"{base}/api/chat", "POST", chat_body,
                                          {"Content-Type": "application/json"}, timeout=120)
                    chat_result = {"status": "pass", "elapsed_seconds": round(time.perf_counter() - chat_started, 3),
                                   "has_source_citation": any(source.get("document_id") == document_id for source in chat.get("sources", []))}
                except HTTPError as error:
                    chat_result = {"status": f"http_{error.code}"}

            stop_sampling.set()
            sampler.join(timeout=1)
            report = {
                    "api_base": base,
                    "pdf_filename": "invoice_100_pages.pdf",
                    "pdf_size_bytes": len(pdf_bytes),
                    "pdf_page_count": 100,
                    "upload_and_processing_seconds": round(elapsed, 3),
                    "peak_api_process_rss_bytes_sampled": peak_rss,
                    "peak_api_process_rss_mib_sampled": round(peak_rss / (1024 * 1024), 2),
                    "memory_sample_interval_seconds": 0.05,
                    "document_id": document_id,
                    "synthetic_invoice_number": invoice_number,
                    "processing_status": status["processing_status"],
                    "saved_document_page_count": doc.get("total_pages"),
                    "saved_extracted_page_count": len(pages),
                    "all_appendix_markers_present": all_markers,
                    "invoice_number_extracted": invoice.get("invoice_number"),
                    "supplier_extracted": invoice.get("supplier_name"),
                    "grand_total_extracted": invoice.get("total"),
                    "currency_extracted": invoice.get("currency"),
                    "validation_is_valid": (invoice.get("validation") or {}).get("is_valid"),
                    "validation_requires_manual_review": (invoice.get("validation") or {}).get("requires_manual_review"),
                    "validation_error_count": len(validation.get("errors", [])),
                    "validation_warning_count": len(validation.get("warnings", [])),
                    "invoice_extraction_and_validation_pass": invoice_ok,
                    "csv_xlsx_api_results": spreadsheet_results,
                    "live_chat": chat_result,
            }
            report["100_page_api_pipeline_pass"] = (
                status["processing_status"] == "completed" and page_count_ok and all_markers and invoice_ok
            )
            print(json.dumps(report, indent=2))
            return 0 if report["100_page_api_pipeline_pass"] else 2
        finally:
            stop_sampling.set()
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=5)


if __name__ == "__main__":
    raise SystemExit(main())
