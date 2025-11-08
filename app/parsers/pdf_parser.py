from pathlib import Path

import pdfplumber

from app.config import settings

try:
    import pytesseract
except ImportError:  # pragma: no cover - optional dependency at runtime
    pytesseract = None


def parse_pdf(path: Path) -> dict:
    text_chunks: list[str] = []
    tables: list[list[list[str | float | int | None]]] = []
    ocr_snippets: list[str] = []

    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            extracted = page.extract_text() or ""
            if extracted:
                text_chunks.append(extracted)

            page_tables = page.extract_tables() or []
            tables.extend(page_tables)

            if settings.ocr_enabled and pytesseract is not None:
                try:
                    image = page.to_image(resolution=200).original
                    snippet = pytesseract.image_to_string(image)
                    if snippet.strip():
                        ocr_snippets.append(snippet.strip())
                except Exception:
                    # Ignore OCR errors per page to keep pipeline resilient
                    continue

        payload = {
            "type": "pdf",
            "pages": len(pdf.pages),
            "text_preview": text_chunks[:3],
            "tables": tables[:3],
        }
        if ocr_snippets:
            payload["ocr_snippets"] = ocr_snippets[:3]
        return payload
