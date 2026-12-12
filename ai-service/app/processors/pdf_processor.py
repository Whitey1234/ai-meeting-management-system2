
import fitz
import pytesseract

from PIL import Image
from pathlib import Path
from io import BytesIO

def process_pdf(file_path: str) -> dict:
    pdf_path = Path(file_path)

    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {file_path}")

    results = []

    with fitz.open(pdf_path) as document:

        for page_number, page in enumerate(document, start=1):

            text = page.get_text("text").strip()
            extraction_method = "digital"

            # OCR fallback when digital text is missing
            if len(text) < 30:
                pix = page.get_pixmap(
                    matrix=fitz.Matrix(2, 2),
                    alpha=False
                )

                image = Image.open(
                    BytesIO(pix.tobytes("png"))
                )

                text = pytesseract.image_to_string(
                    image,
                    lang="eng"
                ).strip()

                extraction_method = "ocr"

            results.append({
                "page": page_number,
                "method": extraction_method,
                "text": text
            })

    return {
        "filename": pdf_path.name,
        "total_pages": len(results),
        "pages": results
    }