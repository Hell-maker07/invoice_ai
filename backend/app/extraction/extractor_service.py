from app.config import settings
from app.extraction.fallback_extractor import extract_with_local_fallback
from app.extraction.gemini_extractor import extract_with_gemini
from app.extraction.pdf_ocr import DocumentTextResult, extract_document_text
from app.extraction.prompt_guard import inspect_and_sanitize_text
from app.schemas.extraction import ExtractedInvoiceSchema


def extract_invoice_from_file(
    file_path: str, is_retry: bool = False
) -> tuple[ExtractedInvoiceSchema, DocumentTextResult]:
    """
    Full extraction pipeline:
    1. Read PDF/Image via PyMuPDF + Tesseract OCR
    2. Run Prompt Injection Guardrail
    3. Use Gemini API if key configured (validating with Pydantic), else clearly labelled local fallback
    """
    ocr_psm = 4 if is_retry else 6
    doc = extract_document_text(file_path, ocr_psm=ocr_psm)
    sanitized_text, injection_detected, injection_warnings = inspect_and_sanitize_text(
        doc.combined_text
    )

    if settings.GEMINI_API_KEY.strip():
        try:
            schema = extract_with_gemini(
                doc=doc,
                sanitized_text=sanitized_text,
                prompt_injection_detected=injection_detected,
                injection_warnings=injection_warnings,
            )
            return schema, doc
        except Exception as exc:
            fallback_warnings = list(injection_warnings) + [
                f"Gemini API extraction failed ({type(exc).__name__}). The local parser was used."
            ]
            schema = extract_with_local_fallback(
                doc=doc,
                sanitized_text=sanitized_text,
                prompt_injection_detected=injection_detected,
                injection_warnings=fallback_warnings,
                is_retry=is_retry,
            )
            return schema, doc

    schema = extract_with_local_fallback(
        doc=doc,
        sanitized_text=sanitized_text,
        prompt_injection_detected=injection_detected,
        injection_warnings=injection_warnings,
        is_retry=is_retry,
    )
    return schema, doc
