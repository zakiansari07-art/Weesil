from types import SimpleNamespace
from uuid import uuid4

import pytest
from finguard.config import Settings
from finguard.extraction.text import (
    DocumentTextError,
    ExtractedText,
    OCRTextExtractor,
    PDFTextLayerExtractor,
    get_text_extractor,
    text_from_ocr_result,
)
from finguard.ocr.provider import MockTextractAdapter, OCRProviderError, OCRResult, TextLine


def test_text_from_ocr_result_combines_lines_and_table_rows() -> None:
    result = MockTextractAdapter("purchase_order").detect_text(
        "private", "object-key", uuid4(), "purchase_order"
    )

    text = text_from_ocr_result(result)

    assert "PURCHASE ORDER" in text
    assert "PO No: PO-7781" in text
    assert "Industrial supplies | 1 | 10000.00 | 10000.00" in text


def test_text_from_ocr_result_rejects_empty_text() -> None:
    result = OCRResult(provider="mock", lines=[], raw_output={}, tables=[])

    with pytest.raises(DocumentTextError, match="document_text_empty"):
        text_from_ocr_result(result)


def test_ocr_text_extractor_preserves_provider_failure_code() -> None:
    class FailingProvider:
        provider_name = "failing"

        def detect_text(
            self, bucket: str, object_key: str, run_id: object, document_type: str | None = None
        ) -> OCRResult:
            del bucket, object_key, run_id, document_type
            raise OCRProviderError("ocr_space_rate_limited")

    with pytest.raises(DocumentTextError, match="ocr_space_rate_limited"):
        OCRTextExtractor(FailingProvider()).extract("bucket", "key", uuid4())


def test_ocr_text_extractor_wraps_unexpected_errors() -> None:
    class BrokenProvider:
        provider_name = "broken"

        def detect_text(
            self, bucket: str, object_key: str, run_id: object, document_type: str | None = None
        ) -> OCRResult:
            del bucket, object_key, run_id, document_type
            raise RuntimeError("storage unavailable")

    with pytest.raises(DocumentTextError, match="document_text_extraction_failed"):
        OCRTextExtractor(BrokenProvider()).extract("bucket", "key", uuid4())


def test_text_extractor_selection_supports_ocr_space_textract_and_mock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    monkeypatch.setattr(
        "finguard.extraction.text.get_settings",
        lambda: Settings(ocr_provider="ocr_space", ocr_space_api_key="key"),
    )
    ocr_space = get_text_extractor()
    assert isinstance(ocr_space, PDFTextLayerExtractor)
    assert isinstance(ocr_space.fallback, OCRTextExtractor)
    assert ocr_space.fallback.provider.__class__.__name__ == "OCRSpaceAdapter"

    monkeypatch.setattr(
        "finguard.extraction.text.get_settings",
        lambda: Settings(ocr_provider="textract"),
    )
    textract = get_text_extractor()
    assert isinstance(textract, PDFTextLayerExtractor)
    assert isinstance(textract.fallback, OCRTextExtractor)
    assert textract.fallback.provider.__class__.__name__ == "TextractAdapter"

    monkeypatch.setattr(
        "finguard.extraction.text.get_settings",
        lambda: Settings(ocr_provider="mock", mock_textract_fixture="invoice"),
    )
    mock_extractor = get_text_extractor("purchase_order")
    assert isinstance(mock_extractor, OCRTextExtractor)
    assert isinstance(mock_extractor.provider, MockTextractAdapter)
    assert mock_extractor.provider.fixture == "purchase_order"


class _FallbackTextExtractor:
    def __init__(self) -> None:
        self.calls = 0

    def extract(
        self, bucket: str, object_key: str, run_id: object, document_type: str | None = None
    ) -> ExtractedText:
        del bucket, object_key, run_id, document_type
        self.calls += 1
        return ExtractedText(provider="ocr_fallback", text="fallback OCR text")


def test_pdf_text_layer_prefers_embedded_text_before_ocr(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakePdfReader:
        def __init__(self, _stream: object) -> None:
            self.pages = [
                SimpleNamespace(extract_text=lambda: "TAX INVOICE\nInvoice No: INV-PDF-1"),
                SimpleNamespace(extract_text=lambda: "Total Amount: INR 1,180.00"),
            ]

    monkeypatch.setattr(
        "finguard.extraction.text.storage.read_document_bytes", lambda _key: b"%PDF-1.7 text"
    )
    monkeypatch.setattr("finguard.extraction.text.PdfReader", FakePdfReader)
    fallback = _FallbackTextExtractor()

    result = PDFTextLayerExtractor(fallback).extract("bucket", "key", uuid4(), "invoice")

    assert result.provider == "pdf_text"
    assert "Invoice No: INV-PDF-1" in result.text
    assert "INR 1,180.00" in result.text
    assert fallback.calls == 0


def test_pdf_text_layer_falls_back_to_ocr_for_scanned_pdf_and_images(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class EmptyPdfReader:
        def __init__(self, _stream: object) -> None:
            self.pages = [SimpleNamespace(extract_text=lambda: "")]

    monkeypatch.setattr("finguard.extraction.text.PdfReader", EmptyPdfReader)
    monkeypatch.setattr(
        "finguard.extraction.text.storage.read_document_bytes", lambda _key: b"%PDF-1.7 scan"
    )
    fallback = _FallbackTextExtractor()

    result = PDFTextLayerExtractor(fallback).extract("bucket", "key", uuid4())

    assert result.provider == "ocr_fallback"
    assert result.text == "fallback OCR text"
    assert fallback.calls == 1

    monkeypatch.setattr(
        "finguard.extraction.text.storage.read_document_bytes",
        lambda _key: b"\x89PNG\r\n\x1a\nrest",
    )
    image_result = PDFTextLayerExtractor(fallback).extract("bucket", "key", uuid4())
    assert image_result.provider == "ocr_fallback"
    assert fallback.calls == 2


def test_pdf_text_layer_falls_back_when_pdf_read_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_read(_key: str) -> bytes:
        raise RuntimeError("storage unavailable")

    monkeypatch.setattr("finguard.extraction.text.storage.read_document_bytes", fail_read)
    fallback = _FallbackTextExtractor()

    result = PDFTextLayerExtractor(fallback).extract("bucket", "key", uuid4())

    assert result.provider == "ocr_fallback"
    assert fallback.calls == 1


def test_ocr_space_lines_are_not_duplicated_with_parsed_tables() -> None:
    result = OCRResult(
        provider="ocr_space",
        lines=[
            TextLine(text="PURCHASE ORDER"),
            TextLine(text="| Item | Qty |"),
            TextLine(text="| Bolts | 10 |"),
        ],
        raw_output={},
        tables=[
            [
                [TextLine(text="Item"), TextLine(text="Qty")],
                [TextLine(text="Bolts"), TextLine(text="10")],
            ]
        ],
    )

    text = text_from_ocr_result(result)

    assert text.count("Bolts") == 1
