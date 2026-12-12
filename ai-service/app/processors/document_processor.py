"""Unified text extraction for supported business documents."""
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import pytesseract
from PIL import Image, ImageOps

from app.processors.pdf_processor import process_pdf

SUPPORTED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".tif", ".tiff", ".xlsx", ".xls", ".csv"}


def _ocr_image(image: Image.Image) -> str:
    rgb = ImageOps.exif_transpose(image).convert("RGB")
    array = np.asarray(rgb)
    gray = cv2.cvtColor(array, cv2.COLOR_RGB2GRAY)
    if min(gray.shape) < 1200:
        scale = min(2.0, 1200 / max(1, min(gray.shape)))
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    denoised = cv2.medianBlur(gray, 3)
    binary = cv2.threshold(denoised, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    text = pytesseract.image_to_string(binary, lang="eng", config="--oem 3 --psm 6").strip()
    if len(text) < 12:
        text = pytesseract.image_to_string(gray, lang="eng", config="--oem 3 --psm 11").strip()
    return text


def process_document(file_path: str | Path) -> dict:
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError("Document does not exist")
    if path.stat().st_size == 0:
        raise ValueError("Document is empty")
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file type: {suffix or '(no extension)'}")

    if suffix == ".pdf":
        result = process_pdf(str(path))
        result["document_type"] = "pdf"
        result["text"] = "\n\n".join(page["text"] for page in result["pages"])
        return result

    if suffix in {".jpg", ".jpeg", ".png", ".tif", ".tiff"}:
        try:
            with Image.open(path) as source:
                frames = []
                for number, frame in enumerate(ImageSequenceIterator(source), start=1):
                    frames.append({"page": number, "method": "ocr", "text": _ocr_image(frame)})
        except Exception as error:
            raise ValueError("Image could not be decoded or processed") from error
        return {"filename": path.name, "document_type": "image", "total_pages": len(frames),
                "pages": frames, "text": "\n\n".join(page["text"] for page in frames)}

    try:
        if suffix == ".csv":
            sheets = {"CSV": pd.read_csv(path, dtype=str, keep_default_na=False)}
        else:
            sheets = pd.read_excel(path, sheet_name=None, dtype=str, keep_default_na=False)
    except Exception as error:
        raise ValueError("Spreadsheet could not be decoded or processed") from error
    pages = []
    for sheet_name, frame in sheets.items():
        frame = frame.fillna("")
        rendered = ["\t".join(map(str, frame.columns))]
        rendered.extend("\t".join(map(str, row)) for row in frame.itertuples(index=False, name=None))
        pages.append({"page": len(pages) + 1, "sheet": str(sheet_name), "method": "spreadsheet", "text": "\n".join(rendered)})
    return {"filename": path.name, "document_type": "spreadsheet", "total_pages": len(pages),
            "pages": pages, "text": "\n\n".join(page["text"] for page in pages)}


def ImageSequenceIterator(image: Image.Image):
    """Yield each frame of a multi-page TIFF, or its single still frame."""
    count = getattr(image, "n_frames", 1)
    for index in range(count):
        image.seek(index)
        yield image.copy()
