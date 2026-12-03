from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional
import io

import pymupdf as fitz
from PIL import Image, ImageOps, ImageEnhance
import pytesseract


SUPPORTED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}


class DocumentReadError(Exception):
    """Raised when a document is unsupported, empty, or corrupt."""


@dataclass
class PageText:
    page_number: int
    text: str
    source_type: str  # pdf_text | pdf_ocr | image_ocr
    ocr_confidence: float = 1.0


@dataclass
class DocumentTextResult:
    pages: List[PageText]
    combined_text: str
    is_scanned: bool
    mean_ocr_confidence: float
    page_count: int
    warnings: List[str] = field(default_factory=list)


def _run_ocr_on_image(img: Image.Image, psm: int = 6) -> tuple[str, float]:
    """Run Tesseract OCR on a PIL image and compute mean word confidence (0..1)."""
    gray = ImageOps.grayscale(img)
    # Upscale small images so Tesseract reads invoice digits accurately
    if gray.width < 1200:
        scale = max(2, int(1400 / max(gray.width, 1)))
        gray = gray.resize((gray.width * scale, gray.height * scale), Image.Resampling.LANCZOS)
    gray = ImageEnhance.Contrast(gray).enhance(1.5)

    config = f"--psm {psm}"
    data = pytesseract.image_to_data(gray, config=config, output_type=pytesseract.Output.DICT)
    confs = []
    for c in data.get("conf", []):
        try:
            val = float(c)
            if val >= 0:
                confs.append(val / 100.0)
        except (ValueError, TypeError):
            continue

    text = pytesseract.image_to_string(gray, config=config)
    mean_conf = sum(confs) / len(confs) if confs else (0.55 if text.strip() else 0.0)
    return text.strip(), round(min(max(mean_conf, 0.0), 1.0), 3)


def _extract_pdf_page_ordered(page) -> str:
    """Reconstruct horizontal reading lines by grouping PyMuPDF words along Y bands."""
    words = page.get_text("words") or []
    if not words:
        return (page.get_text("text") or "").strip()

    # word tuple: (x0, y0, x1, y1, word, block_no, line_no, word_no)
    words_sorted = sorted(words, key=lambda w: (round(w[1] / 5.0), w[0]))
    lines: List[List[tuple]] = []
    for w in words_sorted:
        if not lines:
            lines.append([w])
            continue
        prev_y = lines[-1][0][1]
        if abs(w[1] - prev_y) <= 4.5:
            lines[-1].append(w)
        else:
            lines.append([w])

    rendered_lines = []
    for line_words in lines:
        line_words.sort(key=lambda w: w[0])
        rendered_lines.append(" ".join(w[4] for w in line_words))
    return "\n".join(rendered_lines).strip()


def extract_document_text(file_path: str, ocr_psm: int = 6) -> DocumentTextResult:
    """Extract text from PDF, scanned PDF, JPG, or PNG using PyMuPDF and Tesseract OCR."""
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        raise DocumentReadError(f"File not found: {file_path}")

    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise DocumentReadError(
            f"Unsupported file type '{ext}'. Supported formats: PDF, JPG, JPEG, PNG."
        )

    if path.stat().st_size == 0:
        raise DocumentReadError("Uploaded document is empty (0 bytes).")

    warnings: List[str] = []
    pages: List[PageText] = []
    is_scanned = False

    if ext == ".pdf":
        try:
            doc = fitz.open(str(path))
        except Exception as exc:
            raise DocumentReadError(f"Corrupt or unreadable PDF document: {exc}") from exc

        try:
            if doc.page_count == 0:
                raise DocumentReadError("PDF contains zero pages.")

            for idx in range(doc.page_count):
                page = doc.load_page(idx)
                raw_text = _extract_pdf_page_ordered(page)
                if len(raw_text) >= 40:
                    pages.append(
                        PageText(
                            page_number=idx + 1,
                            text=raw_text,
                            source_type="pdf_text",
                            ocr_confidence=0.98,
                        )
                    )
                else:
                    is_scanned = True
                    try:
                        pix = page.get_pixmap(dpi=250)
                        img = Image.open(io.BytesIO(pix.tobytes("png")))
                        ocr_text, ocr_conf = _run_ocr_on_image(img, psm=ocr_psm)
                        pages.append(
                            PageText(
                                page_number=idx + 1,
                                text=ocr_text,
                                source_type="pdf_ocr",
                                ocr_confidence=ocr_conf,
                            )
                        )
                        if ocr_conf < 0.72:
                            warnings.append(
                                f"Low OCR confidence ({ocr_conf:.2f}) on scanned PDF page {idx + 1}."
                            )
                    except Exception as ocr_exc:
                        warnings.append(f"OCR failed on PDF page {idx + 1}: {ocr_exc}")
                        pages.append(
                            PageText(
                                page_number=idx + 1,
                                text=raw_text,
                                source_type="pdf_ocr",
                                ocr_confidence=0.2,
                            )
                        )
        finally:
            doc.close()

    else:
        is_scanned = True
        try:
            with Image.open(str(path)) as img:
                img.verify()
            with Image.open(str(path)) as img:
                rgb_img = img.convert("RGB")
                ocr_text, ocr_conf = _run_ocr_on_image(rgb_img, psm=ocr_psm)
        except Exception as exc:
            raise DocumentReadError(f"Corrupt or unreadable image document: {exc}") from exc

        if ocr_conf < 0.72:
            warnings.append(f"Low OCR confidence ({ocr_conf:.2f}) on image document.")
        pages.append(
            PageText(
                page_number=1,
                text=ocr_text,
                source_type="image_ocr",
                ocr_confidence=ocr_conf,
            )
        )

    combined = "\n\n".join(p.text for p in pages if p.text).strip()
    if not combined:
        raise DocumentReadError(
            "No readable text could be extracted from the document (empty or illegible)."
        )

    mean_conf = sum(p.ocr_confidence for p in pages) / len(pages)
    return DocumentTextResult(
        pages=pages,
        combined_text=combined,
        is_scanned=is_scanned,
        mean_ocr_confidence=round(mean_conf, 3),
        page_count=len(pages),
        warnings=warnings,
    )
