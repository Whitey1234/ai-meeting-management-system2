
import fitz
import pytesseract
import cv2
import numpy as np

from PIL import Image
from pathlib import Path
from io import BytesIO


def process_pdf(file_path: str) -> dict:
    pdf_path = Path(file_path)

    if not pdf_path.exists():
        raise FileNotFoundError("PDF not found")
    if pdf_path.stat().st_size == 0:
        raise ValueError("PDF is empty")

    results = []

    try:
      with fitz.open(pdf_path) as document:
        for page_number, page in enumerate(document, start=1):

            text = page.get_text("text").strip()
            extraction_method = "digital"

            if len(text) < 30:
                pix = page.get_pixmap(
                    matrix=fitz.Matrix(3, 3),
                    alpha=False
                )

                image = Image.open(
                    BytesIO(pix.tobytes("png"))
                ).convert("RGB")

                image_array = np.array(image)

                gray = cv2.cvtColor(
                    image_array,
                    cv2.COLOR_RGB2GRAY
                )

                resized = cv2.resize(
                    gray,
                    None,
                    fx=1.5,
                    fy=1.5,
                    interpolation=cv2.INTER_CUBIC
                )

                processed_image = cv2.threshold(
                    resized,
                    0,
                    255,
                    cv2.THRESH_BINARY + cv2.THRESH_OTSU
                )[1]

                text = pytesseract.image_to_string(
                    processed_image,
                    lang="eng",
                    config="--oem 3 --psm 6"
                ).strip()

                extraction_method = "ocr"

            results.append({
                "page": page_number,
                "method": extraction_method,
                "text": text
            })
    except fitz.FileDataError as error:
        raise ValueError("PDF is corrupted or cannot be decoded") from error

    return {
        "filename": pdf_path.name,
        "total_pages": len(results),
        "pages": results
    }
