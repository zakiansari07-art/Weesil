"""Text extraction stage that runs before PII redaction and LLM processing."""

from __future__ import annotations

import re
from io import BytesIO
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel
from pypdf import PdfReader

from finguard import storage
from finguard.config import get_settings
from finguard.ocr.provider import (
    MockTextractAdapter,
    OCRProvider,
    OCRProviderError,
    OCRResult,
    OCRSpaceAdapter,
    TextractAdapter,
)


class DocumentTextError(RuntimeError):
    """Raised when text cannot be extracted from the private document."""

    def __init__(self, failure_code: str) -> None:
        super().__init__(failure_code)
        self.failure_code = failure_code


class ExtractedText(BaseModel):
    provider: str
    text: str


class TextExtractor(Protocol):
    def extract(
        self,
        bucket: str,
        object_key: str,
        run_id: UUID,
        document_type: str | None = None,
    ) -> ExtractedText: ...


def _normalize_line(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().lower()


def text_from_ocr_result(result: OCRResult) -> str:
    lines = [line.text.strip() for line in result.lines if line.text.strip()]
    existing = {_normalize_line(line) for line in lines}
    additions: list[str] = []
    if result.provider != "ocr_space":
        for table in result.tables:
            for row in table:
                cells = [cell.text.strip() for cell in row]
                if not any(cells):
                    continue
                rendered = " | ".join(cell or "" for cell in cells).strip()
                if rendered and _normalize_line(rendered) not in existing:
                    additions.append(rendered)
    parts = lines + ([""] if lines and additions else []) + additions
    text = "\n".join(parts).strip()
    if not text:
        raise DocumentTextError("document_text_empty")
    return text


class OCRTextExtractor:
    def __init__(self, provider: OCRProvider) -> None:
        self.provider = provider

    def extract(
        self,
        bucket: str,
        object_key: str,
        run_id: UUID,
        document_type: str | None = None,
    ) -> ExtractedText:
        try:
            result = self.provider.detect_text(bucket, object_key, run_id, document_type)
        except OCRProviderError as exc:
            raise DocumentTextError(exc.failure_code) from exc
        except Exception as exc:
            raise DocumentTextError("document_text_extraction_failed") from exc
        return ExtractedText(
            provider=result.provider,
            text=text_from_ocr_result(result),
        )


class PDFTextLayerExtractor:
    """Prefer an embedded PDF text layer and fall back to OCR for scans and images."""

    def __init__(self, fallback: TextExtractor) -> None:
        self.fallback = fallback

    def extract(
        self,
        bucket: str,
        object_key: str,
        run_id: UUID,
        document_type: str | None = None,
    ) -> ExtractedText:
        try:
            content = storage.read_document_bytes(object_key)
        except Exception:
            content = None
        if content and content.startswith(b"%PDF-"):
            try:
                reader = PdfReader(BytesIO(content))
                pages = [
                    page_text.strip()
                    for page in reader.pages
                    if (page_text := (page.extract_text() or "")).strip()
                ]
                text = "\n".join(pages).strip()
            except Exception:
                text = ""
            if len(re.sub(r"\s+", "", text)) >= 20:
                return ExtractedText(provider="pdf_text", text=text)
        return self.fallback.extract(bucket, object_key, run_id, document_type)


def get_text_extractor(document_type: str | None = None) -> TextExtractor:
    settings = get_settings()
    if settings.ocr_provider == "textract":
        return PDFTextLayerExtractor(OCRTextExtractor(TextractAdapter()))
    if settings.ocr_provider == "ocr_space":
        return PDFTextLayerExtractor(OCRTextExtractor(OCRSpaceAdapter()))
    fixture = {
        "purchase_order": "purchase_order",
        "goods_receipt": "grn",
    }.get(document_type or "", settings.mock_textract_fixture)
    return OCRTextExtractor(MockTextractAdapter(fixture))
