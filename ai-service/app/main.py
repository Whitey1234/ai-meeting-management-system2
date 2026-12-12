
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
from fastapi.encoders import jsonable_encoder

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

# all api come from mongodb database 


@app.post("/api/documents/pdf")
async def upload_pdf(file: UploadFile = File(...)):
    # Upload function code
    pass


@app.get("/api/documents")
async def get_documents(
    limit: int = Query(default=20, ge=1, le=100),
    skip: int = Query(default=0, ge=0)
):
    try:
        total = documents_collection.count_documents({})

        documents = list(
            documents_collection.find(
                {},
                {"_id": 0, "extracted_text": 0}
            )
            .sort("created_at", -1)
            .skip(skip)
            .limit(limit)
        )

        return jsonable_encoder({
            "success": True,
            "total": total,
            "count": len(documents),
            "documents": documents
        })

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=str(error)
        )

@app.get("/api/documents/search")
async def search_documents(q: str = Query(..., min_length=1)):
    try:
        search_query = {
            "$or": [
                {"invoice_number": {"$regex": q, "$options": "i"}},
                {"supplier_name": {"$regex": q, "$options": "i"}},
                {"customer_name": {"$regex": q, "$options": "i"}}
            ]
        }

        invoices = list(
            invoices_collection.find(
                search_query,
                {"_id": 0}
            ).limit(50)
        )

        return jsonable_encoder({
            "success": True,
            "query": q,
            "count": len(invoices),
            "results": invoices
        })

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=str(error)
        )


@app.get("/api/documents/{document_id}")
async def get_document(document_id: str):
    try:
        document = documents_collection.find_one(
            {"document_id": document_id},
            {"_id": 0}
        )

        if not document:
            raise HTTPException(
                status_code=404,
                detail="Document not found"
            )

        invoice = invoices_collection.find_one(
            {"document_id": document_id},
            {"_id": 0}
        )

        return jsonable_encoder({
            "success": True,
            "document": document,
            "invoice": invoice
        })

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=str(error)
        )



@app.patch("/api/documents/{document_id}/correction")
async def correct_invoice(document_id: str, corrections: dict):
    try:
        existing_invoice = invoices_collection.find_one(
            {"document_id": document_id},
            {"_id": 0}
        )

        if not existing_invoice:
            raise HTTPException(
                status_code=404,
                detail="Invoice not found"
            )

        allowed_fields = {
            "invoice_number",
            "invoice_date",
            "supplier_name",
            "customer_name",
            "subtotal",
            "tax",
            "shipping",
            "total",
            "currency",
            "line_items"
        }

        invalid_fields = set(corrections.keys()) - allowed_fields

        if invalid_fields:
            raise HTTPException(
                status_code=400,
                detail={
                    "message": "Invalid correction fields",
                    "invalid_fields": list(invalid_fields)
                }
            )

        updated_invoice = {
            **existing_invoice,
            **corrections
        }

        updated_invoice.pop("_id", None)

        validation_result = validate_invoice(updated_invoice)

        updated_invoice["validation"] = validation_result
        updated_invoice["updated_at"] = datetime.now(timezone.utc)

        invoices_collection.update_one(
            {"document_id": document_id},
            {
                "$set": {
                    **updated_invoice
                }
            }
        )

        processing_history_collection.insert_one({
            "document_id": document_id,
            "action": "manual_correction",
            "corrections": corrections,
            "validation": validation_result,
            "created_at": datetime.now(timezone.utc)
        })

        return jsonable_encoder({
            "success": True,
            "message": "Invoice corrected successfully",
            "invoice": updated_invoice,
            "validation": validation_result
        })

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=str(error)
        )
