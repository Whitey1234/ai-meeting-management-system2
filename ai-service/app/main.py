
from fastapi import FastAPI, UploadFile, File, HTTPException
from pathlib import Path
import shutil
import uuid

from app.processors.pdf_processor import process_pdf
from app.extraction.invoice_extractor import extract_invoice
from app.validation.invoice_validator import validate_invoice


app = FastAPI(
    title="AI Document Intelligence API",
    description="AI-powered document processing and invoice validation",
    version="1.0.0"
)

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
