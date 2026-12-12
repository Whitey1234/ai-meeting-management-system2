"""FastAPI document intelligence API."""
import logging
import os
import json
import re
import urllib.request
import urllib.error
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import BackgroundTasks, FastAPI, File, Header, HTTPException, Query, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware

from app.database import (database_available, documents_collection, initialize_database,
                          invoices_collection, processing_history_collection)
from app.extraction import invoice_extractor
from app.extraction.chat_assistant import answer_document_question
from app.extraction.invoice_extractor import extract_invoice
from app.processors.document_processor import SUPPORTED_EXTENSIONS, process_document
from app.schemas.chat import DocumentChatRequest
from app.validation.invoice_validator import validate_invoice

logger = logging.getLogger(__name__)
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
app = FastAPI(title="AI Document Intelligence API", version="1.1.0")
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000").split(","),
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

PROJECT_ROOT = Path(__file__).resolve().parents[2]
UPLOAD_DIR = PROJECT_ROOT / "storage" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_MB", "25")) * 1024 * 1024
_database_initialized = False


def utcnow():
    return datetime.now(timezone.utc)


def _storage_required():
    global _database_initialized
    if not database_available():
        raise HTTPException(status_code=503, detail="Database storage is unavailable; configure MONGODB_URI")
    if not _database_initialized:
        _database_initialized = initialize_database()


def _safe_document(document: dict | None):
    if not document:
        return document
    document.pop("_id", None)
    document.pop("stored_filename", None)
    document.pop("file_path", None)
    return jsonable_encoder(document, custom_encoder={})


def _history(document_id: str, payload: dict):
    if database_available():
        processing_history_collection.insert_one({"document_id": document_id, "created_at": utcnow(), **payload})


def _dispatch_processing(document_id: str, background_tasks: BackgroundTasks):
    """Prefer the BullMQ bridge when configured; fall back to FastAPI background tasks."""
    if os.getenv("REDIS_URL"):
        payload = json.dumps({"document_id": document_id}).encode()
        request = urllib.request.Request(
            os.getenv("WORKER_QUEUE_URL", "http://127.0.0.1:8001/enqueue"), data=payload,
            headers={"Content-Type": "application/json", "X-Worker-Token": os.getenv("WORKER_TOKEN", "")}, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=2) as response:
                if response.status == 202:
                    return "queued"
        except (urllib.error.URLError, TimeoutError, ValueError) as error:
            logger.warning("BullMQ unavailable; processing locally: %s", error)
    background_tasks.add_task(_process_stored_document, document_id)
    return "queued"


def _process_stored_document(document_id: str):
    if not database_available():
        logger.error("Cannot process %s: MongoDB unavailable", document_id)
        return
    document = documents_collection.find_one({"document_id": document_id})
    if not document:
        logger.error("Cannot process missing document %s", document_id)
        return
    try:
        documents_collection.update_one({"document_id": document_id}, {"$set": {"processing_status": "processing"}})
        result = process_document(UPLOAD_DIR / document["stored_filename"])
        invoice = extract_invoice(result.get("text", ""))
        validation = validate_invoice(invoice)
        duplicate = False
        if invoice.get("invoice_number") and invoice.get("supplier_name"):
            duplicate = invoices_collection.find_one({"invoice_number": invoice["invoice_number"],
                                                        "supplier_name": invoice["supplier_name"],
                                                        "document_id": {"$ne": document_id}}) is not None
        if duplicate:
            validation["requires_manual_review"] = True
            validation["warnings"].append({"field": "invoice_number", "type": "duplicate_invoice",
                                            "message": "A document with this supplier and invoice number already exists"})
        now = utcnow()
        documents_collection.update_one({"document_id": document_id}, {"$set": {
            "processing_status": "completed", "processed_at": now, "total_pages": result["total_pages"],
            "extracted_text": result, "requires_manual_review": validation["requires_manual_review"]
        }})
        invoices_collection.update_one({"document_id": document_id}, {"$set": {
            **invoice, "validation": validation, "is_duplicate": duplicate, "updated_at": now
        }}, upsert=True)
        _history(document_id, {"status": "completed", "duplicate": duplicate,
                               "manual_review_required": validation["requires_manual_review"]})
        return {"success": True, "document_id": document_id, "processing_status": "completed"}
    except Exception as error:
        logger.exception("Document processing failed for %s", document_id)
        documents_collection.update_one({"document_id": document_id}, {"$set": {
            "processing_status": "failed", "processing_error": str(error)[:500], "processed_at": utcnow()
        }})
        _history(document_id, {"status": "failed", "error": str(error)[:500]})
        raise RuntimeError("Document processing failed") from error


async def _save_upload(file: UploadFile) -> dict:
    name = Path(file.filename or "").name
    suffix = Path(name).suffix.lower()
    if not name or suffix not in SUPPORTED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Unsupported file type")
    document_id = str(uuid.uuid4())
    stored_name = f"{document_id}{suffix}"
    destination = UPLOAD_DIR / stored_name
    size = 0
    try:
        with destination.open("wb") as target:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=413, detail=f"File exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit")
                target.write(chunk)
        if size == 0:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    finally:
        await file.close()
    return {"document_id": document_id, "original_filename": name, "stored_filename": stored_name,
            "file_type": suffix.lstrip("."), "file_size": size, "created_at": utcnow(),
            "processing_status": "queued"}


@app.get("/")
async def root():
    return {"message": "AI Document Intelligence API is running", "storage_available": database_available()}


@app.get("/health")
async def health():
    return {"status": "healthy", "storage_available": database_available()}


@app.post("/internal/documents/{document_id}/process")
async def internal_process(document_id: str, worker_token: str = Header(default="", alias="X-Worker-Token")):
    configured_token = os.getenv("WORKER_TOKEN")
    if not configured_token or worker_token != configured_token:
        raise HTTPException(status_code=401, detail="Worker authentication failed")
    _storage_required()
    existing = documents_collection.find_one({"document_id": document_id})
    if not existing:
        raise HTTPException(status_code=404, detail="Document not found")
    if existing.get("processing_status") == "completed":
        return {"success": True, "document_id": document_id, "processing_status": "completed", "duplicate_job": True}
    return _process_stored_document(document_id)


@app.post("/api/documents/upload")
async def upload_document(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    _storage_required()
    metadata = await _save_upload(file)
    documents_collection.insert_one(metadata)
    _history(metadata["document_id"], {"status": "queued", "action": "uploaded"})
    _dispatch_processing(metadata["document_id"], background_tasks)
    return {"success": True, "document_id": metadata["document_id"], "processing_status": "queued",
            "original_filename": metadata["original_filename"]}


@app.post("/api/documents/upload-multiple")
async def upload_multiple(background_tasks: BackgroundTasks, files: list[UploadFile] = File(...)):
    _storage_required()
    if not files:
        raise HTTPException(status_code=400, detail="Select at least one document")
    results = []
    for file in files:
        try:
            metadata = await _save_upload(file)
            documents_collection.insert_one(metadata)
            _history(metadata["document_id"], {"status": "queued", "action": "uploaded"})
            _dispatch_processing(metadata["document_id"], background_tasks)
            results.append({"success": True, "document_id": metadata["document_id"],
                            "original_filename": metadata["original_filename"], "processing_status": "queued"})
        except HTTPException as error:
            results.append({"success": False, "filename": file.filename, "error": error.detail})
        except Exception:
            logger.exception("Upload failed for batch entry")
            results.append({"success": False, "filename": file.filename, "error": "Upload could not be saved"})
    return {"success": any(row["success"] for row in results), "count": len(results), "results": results}


@app.post("/api/chat")
async def document_chat(request: DocumentChatRequest):
    _storage_required()
    if invoice_extractor.client is None:
        raise HTTPException(status_code=503, detail="AI chat is not configured; set GEMINI_API_KEY")
    document_ids = list(dict.fromkeys(request.document_ids))
    if not document_ids:
        raise HTTPException(status_code=422, detail="Select at least one document")

    contexts = []
    for document_id in document_ids:
        document = documents_collection.find_one({"document_id": document_id}, {"_id": 0})
        if not document:
            raise HTTPException(status_code=404, detail="A selected document was not found")
        if document.get("processing_status") != "completed":
            raise HTTPException(status_code=409, detail="Wait until every selected document has completed processing")
        invoice = invoices_collection.find_one({"document_id": document_id}, {"_id": 0})
        if not invoice:
            raise HTTPException(status_code=409, detail="Invoice extraction is not available for a selected document")
        fields = ("invoice_number", "invoice_date", "supplier_name", "customer_name", "subtotal", "tax",
                  "shipping", "total", "currency", "line_items", "validation", "is_duplicate")
        safe_invoice = {key: invoice.get(key) for key in fields if key in invoice}
        extracted = document.get("extracted_text") or {}
        source_text = extracted.get("text") or "\n\n".join(
            page.get("text", "") for page in extracted.get("pages", []) if isinstance(page, dict))
        contexts.append({"document_id": document_id,
                         "filename": document.get("original_filename", "Document"),
                         "invoice_json": json.dumps(safe_invoice, ensure_ascii=False, default=str),
                         "text": source_text[:12000]})

    try:
        answer = answer_document_question(request.question, contexts, [turn.model_dump() for turn in request.history])
    except RuntimeError as error:
        if "not configured" in str(error):
            raise HTTPException(status_code=503, detail=str(error)) from error
        raise HTTPException(status_code=502, detail="AI chat failed; please retry") from error
    return {"answer": answer, "sources": [{"document_id": row["document_id"], "filename": row["filename"]} for row in contexts]}


# Legacy endpoint retained for existing clients; processing now uses the unified pipeline.
@app.post("/api/documents/pdf")
async def upload_pdf(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    if Path(file.filename or "").suffix.lower() != ".pdf":
        raise HTTPException(status_code=415, detail="Only PDF files are allowed")
    return await upload_document(background_tasks, file)


@app.get("/api/documents")
async def get_documents(limit: int = Query(default=20, ge=1, le=100), skip: int = Query(default=0, ge=0)):
    _storage_required()
    total = documents_collection.count_documents({})
    docs = list(documents_collection.find({}, {"_id": 0, "extracted_text": 0, "stored_filename": 0}).sort("created_at", -1).skip(skip).limit(limit))
    ids = [doc["document_id"] for doc in docs]
    invoice_map = {item["document_id"]: item for item in invoices_collection.find({"document_id": {"$in": ids}}, {"_id": 0, "document_id": 1, "invoice_number": 1, "supplier_name": 1})}
    for doc in docs:
        doc.update({key: invoice_map.get(doc["document_id"], {}).get(key) for key in ("invoice_number", "supplier_name")})
    return jsonable_encoder({"success": True, "total": total, "count": len(docs), "documents": docs})


@app.get("/api/documents/search")
async def search_documents(q: str = Query(..., min_length=1, max_length=200)):
    _storage_required()
    escaped = re.escape(q.strip())
    if not escaped:
        raise HTTPException(status_code=400, detail="Search query is empty")
    search_filter = {"$or": [{field: {"$regex": escaped, "$options": "i"}} for field in ("invoice_number", "supplier_name", "customer_name")]}
    matches = list(invoices_collection.find(search_filter, {"_id": 0}).limit(50))
    return jsonable_encoder({"success": True, "query": q, "count": len(matches), "results": matches})


@app.get("/api/documents/compare")
async def compare_documents(document_a: str = Query(...), document_b: str = Query(...)):
    _storage_required()
    if document_a == document_b:
        raise HTTPException(status_code=400, detail="Choose two different documents")
    first = invoices_collection.find_one({"document_id": document_a}, {"_id": 0})
    second = invoices_collection.find_one({"document_id": document_b}, {"_id": 0})
    if not first or not second:
        raise HTTPException(status_code=404, detail="Both documents must have completed invoice extraction")
    fields = ("invoice_number", "invoice_date", "supplier_name", "customer_name", "subtotal", "tax", "shipping", "total", "currency", "line_items")
    matching, mismatched, missing = [], [], []
    for field in fields:
        left, right = first.get(field), second.get(field)
        if left is None or right is None:
            missing.append({"field": field, "document_a": left, "document_b": right})
        elif left == right:
            matching.append({"field": field, "value": left})
        else:
            row = {"field": field, "document_a": left, "document_b": right}
            if field in {"subtotal", "tax", "shipping", "total"}:
                try:
                    row["difference"] = round(float(left) - float(right), 2)
                except (ValueError, TypeError):
                    pass
            mismatched.append(row)
    report = {"document_a": document_a, "document_b": document_b, "matching_fields": matching,
              "mismatched_fields": mismatched, "missing_fields": missing,
              "requires_manual_review": bool(mismatched or missing)}
    _history(document_a, {"action": "comparison", "report": report})
    _history(document_b, {"action": "comparison", "report": report})
    return {"success": True, "report": report}


@app.get("/api/documents/{document_id}/status")
async def get_status(document_id: str):
    _storage_required()
    document = documents_collection.find_one({"document_id": document_id}, {"_id": 0, "document_id": 1, "processing_status": 1, "processed_at": 1, "requires_manual_review": 1})
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    return jsonable_encoder({"success": True, **document})


@app.get("/api/documents/{document_id}/history")
async def get_history(document_id: str):
    _storage_required()
    if not documents_collection.find_one({"document_id": document_id}, {"_id": 1}):
        raise HTTPException(status_code=404, detail="Document not found")
    rows = list(processing_history_collection.find({"document_id": document_id}, {"_id": 0}).sort("created_at", 1))
    return jsonable_encoder({"success": True, "document_id": document_id, "count": len(rows), "history": rows})


@app.get("/api/documents/{document_id}")
async def get_document(document_id: str):
    _storage_required()
    document = documents_collection.find_one({"document_id": document_id}, {"_id": 0, "stored_filename": 0, "file_path": 0, "processing_error": 0})
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    invoice = invoices_collection.find_one({"document_id": document_id}, {"_id": 0})
    return jsonable_encoder({"success": True, "document": document, "invoice": invoice})


@app.patch("/api/documents/{document_id}/correction")
async def correct_invoice(document_id: str, corrections: dict[str, Any]):
    _storage_required()
    allowed = {"invoice_number", "invoice_date", "supplier_name", "customer_name", "subtotal", "tax", "shipping", "total", "currency", "line_items"}
    invalid = set(corrections) - allowed
    if invalid:
        raise HTTPException(status_code=400, detail={"message": "Invalid correction fields", "invalid_fields": sorted(invalid)})
    existing = invoices_collection.find_one({"document_id": document_id}, {"_id": 0})
    if not existing:
        raise HTTPException(status_code=404, detail="Invoice not found")
    updated = {**existing, **corrections}
    validation = validate_invoice(updated)
    now = utcnow()
    invoices_collection.update_one({"document_id": document_id}, {"$set": {**corrections, "validation": validation, "updated_at": now}})
    _history(document_id, {"action": "manual_correction", "corrections": corrections, "validation": validation})
    return jsonable_encoder({"success": True, "invoice": {**updated, "validation": validation, "updated_at": now}, "validation": validation})


@app.post("/api/documents/{document_id}/reprocess")
async def reprocess_document(document_id: str, background_tasks: BackgroundTasks):
    _storage_required()
    document = documents_collection.find_one({"document_id": document_id})
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    if document.get("processing_status") in {"queued", "processing"}:
        return {"success": True, "document_id": document_id, "processing_status": document["processing_status"]}
    documents_collection.update_one({"document_id": document_id}, {"$set": {"processing_status": "queued"}, "$unset": {"processing_error": ""}})
    _history(document_id, {"action": "reprocess_requested", "status": "queued"})
    _dispatch_processing(document_id, background_tasks)
    return {"success": True, "document_id": document_id, "processing_status": "queued"}
