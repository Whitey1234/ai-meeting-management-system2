
from fastapi import FastAPI, UploadFile, File, HTTPException
from pathlib import Path
import shutil
import uuid

from app.processors.pdf_processor import process_pdf
from app.extraction.invoice_extractor import extract_invoice
from app.validation.invoice_validator import validate_invoice
from datetime import datetime, timezone

from app.database import (
    initialize_database,
    documents_collection,
    invoices_collection,
    processing_history_collection
)
from fastapi import Query
from bson import ObjectId
app = FastAPI(
    title="AI Document Intelligence API",
    description="AI-powered document processing and invoice validation",
    version="1.0.0"
)

initialize_database()

PROJECT_ROOT = Path(__file__).resolve().parents[2]
UPLOAD_DIR = PROJECT_ROOT / "storage" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@app.get("/")
async def root():
    return {
        "message": "AI Document Intelligence API is running"
    }


@app.get("/health")
async def health():
    return {"status": "healthy"}



@app.post("/api/documents/pdf")
async def upload_pdf(file: UploadFile = File(...)):

    if not file.filename or Path(file.filename).suffix.lower() != ".pdf":
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed"
        )

    file_id = str(uuid.uuid4())
    file_path = UPLOAD_DIR / f"{file_id}.pdf"

    try:
        # 1. Save uploaded PDF
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # 2. Extract PDF text / OCR
        pdf_result = process_pdf(str(file_path))

        full_text = "\n".join(
            page["text"] for page in pdf_result["pages"]
        )

        # 3. AI invoice extraction
        invoice = extract_invoice(full_text)

        # 4. Validate invoice
        validation = validate_invoice(invoice)

        now = datetime.now(timezone.utc)

        # 5. Check duplicate invoice
        duplicate = False

        invoice_number = invoice.get("invoice_number")
        supplier_name = invoice.get("supplier_name")

        if invoice_number and supplier_name:
            existing_invoice = invoices_collection.find_one({
                "invoice_number": invoice_number,
                "supplier_name": supplier_name
            })

            duplicate = existing_invoice is not None

        if duplicate:
            validation["requires_manual_review"] = True
            validation["warnings"].append({
                "field": "invoice_number",
                "type": "duplicate_invoice",
                "message": "This invoice may already exist in the database"
            })

        # 6. Save document metadata and extracted text
        documents_collection.insert_one({
            "document_id": file_id,
            "original_filename": file.filename,
            "stored_filename": file_path.name,
            "file_type": "pdf",
            "total_pages": pdf_result["total_pages"],
            "processing_status": "completed",
            "extracted_text": pdf_result,
            "created_at": now
        })

        # 7. Save invoice result
        invoices_collection.insert_one({
            "document_id": file_id,
            **invoice,
            "validation": validation,
            "is_duplicate": duplicate,
            "created_at": now
        })

        # 8. Save processing history
        processing_history_collection.insert_one({
            "document_id": file_id,
            "status": "completed",
            "duplicate": duplicate,
            "manual_review_required": validation["requires_manual_review"],
            "processed_at": now
        })

        return {
            "success": True,
            "document_id": file_id,
            "processing_status": "completed",
            "duplicate": duplicate,
            "database_saved": True,
            "invoice": invoice,
            "validation": validation
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Document processing failed: {str(error)}"
        )

    finally:
        await file.close()


    if not file.filename or Path(file.filename).suffix.lower() != ".pdf":
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed"
        )

    file_id = str(uuid.uuid4())
    file_path = UPLOAD_DIR / f"{file_id}.pdf"

    try:
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # Step 1: Extract PDF text or OCR
        pdf_result = process_pdf(str(file_path))

        full_text = "\n".join(
            page["text"] for page in pdf_result["pages"]
        )

        # Step 2: AI invoice extraction
        invoice = extract_invoice(full_text)

        # Step 3: Validate invoice
        validation = validate_invoice(invoice)

        return {
            "success": True,
            "document_id": file_id,
            "processing_status": "completed",
            "extracted_text": pdf_result,
            "invoice": invoice,
            "validation": validation
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Document processing failed: {str(error)}"
        )

    finally:
        await file.close()
