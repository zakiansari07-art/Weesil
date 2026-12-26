import json
from types import SimpleNamespace
from typing import Any

import pytest
from finguard.config import Settings
from finguard.extraction.normalize import FORM_FIELDS, to_normalized_data
from finguard.extraction.provider import (
    ExtractionProviderError,
    MockExtractionProvider,
    OpenAIExtractionProvider,
    get_extraction_provider,
)
from finguard.extraction.schemas import (
    ExtractedDocument,
    ExtractionResponse,
    GoodsReceiptExtraction,
    GoodsReceiptLineItem,
    InvoiceExtraction,
    InvoiceLineItem,
    PurchaseOrderExtraction,
    PurchaseOrderLineItem,
)
from pydantic import TypeAdapter, ValidationError
from pytest import MonkeyPatch

document_adapter = TypeAdapter(ExtractedDocument)


def test_strict_invoice_schema_supports_nullable_fields_and_preserves_line_rows() -> None:
    document = InvoiceExtraction.model_validate(
        {
            "document_type": "invoice",
            "document_number": "  INV-1 ",
            "vendor_gstin": " 27abcde1234f1z5 ",
            "vendor_name": "   ",
            "currency": " inr ",
            "subtotal": None,
            "line_items": [
                {"description": "Bolts", "quantity": "10", "unit_price": None, "amount": None},
                {"description": None, "quantity": "2", "unit_price": "5.00", "amount": "10.00"},
            ],
        }
    )

    assert document.document_type == "invoice"
    assert document.document_number == "INV-1"
    assert document.vendor_name is None
    assert document.vendor_gstin == "27ABCDE1234F1Z5"
    assert document.currency == "INR"
    assert document.subtotal is None
    assert document.cgst_amount is None
    assert len(document.line_items) == 2
    assert document.line_items[0].unit_price is None
    assert document.line_items[1].description is None


def test_discriminated_union_selects_type_specific_schema_and_rejects_extra_fields() -> None:
    invoice = document_adapter.validate_python(
        {"document_type": "invoice", "document_number": "INV-2", "total_amount": "42.00"}
    )
    order = document_adapter.validate_python(
        {
            "document_type": "purchase_order",
            "document_number": "PO-2",
            "line_items": [{"description": "Nuts", "quantity": "3", "unit_price": "2.00"}],
        }
    )
    receipt = document_adapter.validate_python(
        {
            "document_type": "goods_receipt",
            "document_number": "GRN-2",
            "purchase_order_number": "PO-2",
            "line_items": [{"description": "Nuts", "received_quantity": "3"}],
        }
    )

    assert isinstance(invoice, InvoiceExtraction)
    assert isinstance(order, PurchaseOrderExtraction)
    assert isinstance(receipt, GoodsReceiptExtraction)

    with pytest.raises(ValidationError):
        document_adapter.validate_python(
            {"document_type": "purchase_order", "subtotal": "10.00"}
        )
    with pytest.raises(ValidationError):
        document_adapter.validate_python({"document_type": "invoice", "unexpected": "value"})
    with pytest.raises(ValidationError):
        InvoiceExtraction.model_validate(
            {
                "document_type": "invoice",
                "line_items": [{"description": "Bolts", "unexpected": "value"}],
            }
        )
    with pytest.raises(ValidationError):
        InvoiceExtraction.model_validate({"document_type": "invoice", "subtotal": 100})
    with pytest.raises(ValidationError):
        InvoiceLineItem.model_validate({"description": "Bolts", "quantity": 10})
    with pytest.raises(ValidationError):
        PurchaseOrderLineItem.model_validate({"description": "Bolts", "quantity": 10})
    with pytest.raises(ValidationError):
        GoodsReceiptLineItem.model_validate({"description": "Bolts", "received_quantity": 10})


def test_invoice_mapping_populates_form_fields_and_preserves_line_items() -> None:
    document = InvoiceExtraction(
        document_type="invoice",
        document_number="INV-10",
        document_date="2026-12-18",
        vendor_name="Acme Supplies",
        vendor_gstin="27ABCDE1234F1Z5",
        purchase_order_number="PO-10",
        currency="INR",
        subtotal="1,000.5",
        cgst_amount="₹90",
        sgst_amount="90.00",
        total_amount="1181",
        line_items=[
            InvoiceLineItem(
                item_code="A-1",
                description="Bolts",
                quantity="10.00",
                unit_price="100.05",
                amount="1000.50",
            ),
            InvoiceLineItem(
                item_code=None,
                description="Freight",
                quantity=None,
                unit_price=None,
                amount=None,
            ),
        ],
    )

    data, confidence = to_normalized_data(document)

    assert set(data) == set(FORM_FIELDS)
    assert data["document_type"] == "invoice"
    assert data["document_number"] == "INV-10"
    assert data["subtotal"] == "1000.50"
    assert data["cgst_amount"] == "90.00"
    assert data["total_amount"] == "1181.00"
    assert data["igst_amount"] is None
    assert data["line_description"] == "Bolts"
    assert data["quantity"] == "10"
    assert data["unit_price"] == "100.05"
    lines = json.loads(data["line_items"] or "[]")
    assert lines == [
        {
            "item_code": "A-1",
            "description": "Bolts",
            "quantity": "10",
            "unit_price": "100.05",
            "amount": "1000.50",
        },
        {
            "item_code": None,
            "description": "Freight",
            "quantity": None,
            "unit_price": None,
            "amount": None,
        },
    ]
    assert confidence == {field: None for field in FORM_FIELDS}


def test_goods_receipt_mapping_populates_received_quantity_and_rows() -> None:
    document = GoodsReceiptExtraction(
        document_type="goods_receipt",
        document_number="GRN-1",
        purchase_order_number="PO-1",
        line_items=[
            GoodsReceiptLineItem(description="Bolts", received_quantity="4.00"),
            GoodsReceiptLineItem(description="Nuts", received_quantity=None),
        ],
    )

    data, _ = to_normalized_data(document)

    assert data["purchase_order_number"] == "PO-1"
    assert data["received_quantity"] == "4"
    assert data["quantity"] == "4"
    assert data["line_description"] == "Bolts"
    assert json.loads(data["line_items"] or "[]") == [
        {
            "item_code": None,
            "description": "Bolts",
            "quantity": "4",
            "received_quantity": "4",
        },
        {
            "item_code": None,
            "description": "Nuts",
            "quantity": None,
            "received_quantity": None,
        },
    ]


def test_purchase_order_mapping_exposes_line_items_without_invoice_fields() -> None:
    document = PurchaseOrderExtraction(
        document_type="purchase_order",
        document_number="PO-9",
        line_items=[
            PurchaseOrderLineItem(description="Bolts", quantity="4", unit_price="2.5", amount="10")
        ],
    )

    data, _ = to_normalized_data(document)

    assert data["document_type"] == "purchase_order"
    assert data["subtotal"] is None
    assert data["currency"] is None
    assert data["unit_price"] == "2.50"
    assert json.loads(data["line_items"] or "[]")[0]["amount"] == "10.00"


def test_mock_extraction_provider_returns_typed_fixtures_and_failure() -> None:
    for fixture, expected_type in (
        ("invoice", InvoiceExtraction),
        ("purchase_order", PurchaseOrderExtraction),
        ("grn", GoodsReceiptExtraction),
    ):
        result = MockExtractionProvider(fixture).extract("object-key", "invoice")
        assert result.provider == "mock"
        assert isinstance(result.document, expected_type)
        assert result.raw_output["fixture"] == fixture

    with pytest.raises(ExtractionProviderError, match="mock_extraction_failure"):
        MockExtractionProvider("failure").extract("object-key")
    with pytest.raises(ExtractionProviderError, match="mock_fixture_not_found"):
        MockExtractionProvider("missing").extract("object-key")


def test_extraction_provider_selection_uses_llm_provider() -> None:
    openai_settings = Settings(
        llm_provider="openai",
        openai_api_key="test-key",
        llm_model="gpt-4o-mini",
    )
    mock_settings = Settings(llm_provider="mock", mock_extraction_fixture="grn")

    assert isinstance(get_extraction_provider(openai_settings), OpenAIExtractionProvider)
    mock_provider = get_extraction_provider(mock_settings)
    assert isinstance(mock_provider, MockExtractionProvider)
    assert mock_provider.fixture == "grn"


class FakeCompletions:
    def __init__(self, response: Any | None = None, error: Exception | None = None) -> None:
        self.response = response
        self.error = error
        self.kwargs: dict[str, Any] = {}

    def parse(self, **kwargs: Any) -> Any:
        self.kwargs = kwargs
        if self.error is not None:
            raise self.error
        return self.response


class FakeClient:
    def __init__(self, completions: FakeCompletions) -> None:
        self.chat = SimpleNamespace(completions=completions)


def _settings() -> Settings:
    return Settings(
        llm_provider="openai",
        openai_api_key="test-key",
        llm_model="gpt-4o-mini",
        extraction_timeout_seconds=30,
    )


def test_openai_provider_sends_image_with_strict_response_schema(
    monkeypatch: MonkeyPatch,
) -> None:
    parsed = ExtractionResponse(
        document=InvoiceExtraction(
            document_type="invoice",
            document_number="INV-OPENAI",
            total_amount="100.00",
            line_items=[InvoiceLineItem(description="Bolts", quantity="1")],
        )
    )
    completions = FakeCompletions(
        SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(parsed=parsed))])
    )
    png = b"\x89PNG\r\n\x1a\nrest"
    monkeypatch.setattr(
        "finguard.extraction.provider.storage.read_document_bytes", lambda _key: png
    )

    result = OpenAIExtractionProvider(_settings(), client=FakeClient(completions)).extract(
        "private-key", "invoice"
    )

    assert result.provider == "openai"
    assert result.model == "gpt-4o-mini"
    assert result.document.document_number == "INV-OPENAI"
    assert result.raw_output["document"]["document"]["document_type"] == "invoice"
    assert completions.kwargs["model"] == "gpt-4o-mini"
    assert completions.kwargs["response_format"] is ExtractionResponse
    messages = completions.kwargs["messages"]
    assert messages[0]["role"] == "system"
    assert "untrusted data" in messages[0]["content"]
    content = messages[1]["content"]
    assert content[0]["type"] == "text"
    assert "document type hint: invoice" in content[0]["text"]
    assert content[1]["type"] == "image_url"
    assert content[1]["image_url"]["url"].startswith("data:image/png;base64,")


def test_openai_provider_sends_pdf_as_file_part(monkeypatch: MonkeyPatch) -> None:
    parsed = ExtractionResponse(
        document=PurchaseOrderExtraction(
            document_type="purchase_order",
            document_number="PO-PDF",
            line_items=[PurchaseOrderLineItem(description="Nuts", quantity="2")],
        )
    )
    completions = FakeCompletions(
        SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(parsed=parsed))])
    )
    monkeypatch.setattr(
        "finguard.extraction.provider.storage.read_document_bytes",
        lambda _key: b"%PDF-1.4\nsynthetic",
    )

    result = OpenAIExtractionProvider(_settings(), client=FakeClient(completions)).extract(
        "private-key", "purchase_order"
    )

    assert result.document.document_number == "PO-PDF"
    content = completions.kwargs["messages"][1]["content"]
    assert content[1]["type"] == "file"
    assert content[1]["file"]["filename"] == "document.pdf"
    assert content[1]["file"]["file_data"].startswith("data:application/pdf;base64,")


def test_openai_provider_errors_are_typed(monkeypatch: MonkeyPatch) -> None:
    provider = OpenAIExtractionProvider(_settings(), client=FakeClient(FakeCompletions()))
    with pytest.raises(ExtractionProviderError, match="openai_api_key_missing"):
        OpenAIExtractionProvider(
            Settings(llm_provider="openai", openai_api_key=None), client=None
        ).extract("private-key")

    monkeypatch.setattr(
        "finguard.extraction.provider.storage.read_document_bytes", lambda _key: b""
    )
    with pytest.raises(ExtractionProviderError, match="extraction_document_empty"):
        provider.extract("private-key")

    monkeypatch.setattr(
        "finguard.extraction.provider.storage.read_document_bytes",
        lambda _key: b"not-a-supported-document",
    )
    with pytest.raises(ExtractionProviderError, match="unsupported_document_signature"):
        provider.extract("private-key")

    def fail_read(_key: str) -> bytes:
        raise RuntimeError("storage unavailable")

    monkeypatch.setattr("finguard.extraction.provider.storage.read_document_bytes", fail_read)
    with pytest.raises(ExtractionProviderError, match="document_read_failed"):
        provider.extract("private-key")

    monkeypatch.setattr(
        "finguard.extraction.provider.storage.read_document_bytes",
        lambda _key: b"\x89PNG\r\n\x1a\nrest",
    )
    failed = OpenAIExtractionProvider(
        _settings(), client=FakeClient(FakeCompletions(error=RuntimeError("api failed")))
    )
    with pytest.raises(ExtractionProviderError, match="openai_extraction_failed"):
        failed.extract("private-key")

    missing = OpenAIExtractionProvider(
        _settings(),
        client=FakeClient(
            FakeCompletions(
                SimpleNamespace(
                    choices=[SimpleNamespace(message=SimpleNamespace(parsed=None))]
                )
            )
        ),
    )
    with pytest.raises(ExtractionProviderError, match="openai_extraction_invalid"):
        missing.extract("private-key")


def test_non_numeric_amounts_become_null_instead_of_entering_form_data() -> None:
    document = InvoiceExtraction(
        document_type="invoice",
        subtotal="N/A",
        total_amount="INR 1,180.00",
        line_items=[
            InvoiceLineItem(
                description="Bolts", quantity="2", unit_price="1,000.50", amount="2,001.00"
            )
        ],
    )

    data, _ = to_normalized_data(document)

    assert data["subtotal"] is None
    assert data["total_amount"] == "1180.00"
    assert data["unit_price"] == "1000.50"
    assert json.loads(data["line_items"] or "[]")[0]["amount"] == "2001.00"
