"""Strict, type-specific extraction schemas for AP documents."""

from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator

DocumentType = Literal["invoice", "purchase_order", "goods_receipt"]


def _optional_text(value: object) -> object:
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    return value


OptionalText = Annotated[str | None, BeforeValidator(_optional_text)]


class ExtractionModel(BaseModel):
    """Base model that rejects unknown fields."""

    model_config = ConfigDict(extra="forbid")


class ExtractionBase(ExtractionModel):
    document_type: DocumentType
    document_number: OptionalText = Field(
        default=None, description="Document reference number; null if missing or unreadable."
    )
    document_date: OptionalText = Field(
        default=None, description="Date in YYYY-MM-DD format when legible; else null."
    )
    vendor_name: OptionalText = Field(
        default=None, description="Supplier or vendor name; null if missing or unreadable."
    )
    vendor_gstin: OptionalText = Field(
        default=None, description="15-character supplier GSTIN; null if missing or unreadable."
    )

    @field_validator("vendor_gstin", mode="before")
    @classmethod
    def normalize_gstin(cls, value: object) -> object:
        if isinstance(value, str):
            return "".join(value.split()).upper() or None
        return value


class BaseLineItem(ExtractionModel):
    item_code: OptionalText = Field(
        default=None, description="Item or material code; null if missing or unreadable."
    )
    description: OptionalText = Field(
        default=None, description="Line description; null if missing or unreadable."
    )


class InvoiceLineItem(BaseLineItem):
    quantity: OptionalText = Field(
        default=None, description="Billed quantity as plain decimal text; null if unreadable."
    )
    unit_price: OptionalText = Field(
        default=None, description="Unit price as plain decimal text; null if unreadable."
    )
    amount: OptionalText = Field(
        default=None, description="Line amount as plain decimal text; null if unreadable."
    )


class PurchaseOrderLineItem(BaseLineItem):
    quantity: OptionalText = Field(
        default=None, description="Ordered quantity as plain decimal text; null if unreadable."
    )
    unit_price: OptionalText = Field(
        default=None, description="Ordered unit price as plain decimal text; null if unreadable."
    )
    amount: OptionalText = Field(
        default=None, description="Line amount as plain decimal text; null if unreadable."
    )


class GoodsReceiptLineItem(BaseLineItem):
    received_quantity: OptionalText = Field(
        default=None, description="Received quantity as plain decimal text; null if unreadable."
    )


class InvoiceExtraction(ExtractionBase):
    document_type: Literal["invoice"]
    purchase_order_number: OptionalText = Field(
        default=None, description="Referenced purchase order number; null if absent or unreadable."
    )
    currency: OptionalText = Field(
        default=None, description="ISO currency code such as INR; null if unreadable."
    )
    subtotal: OptionalText = Field(
        default=None, description="Taxable subtotal as plain decimal text; null if unreadable."
    )
    tax_amount: OptionalText = Field(
        default=None, description="Total tax as plain decimal text; null if unreadable."
    )
    cgst_amount: OptionalText = Field(
        default=None, description="CGST amount as plain decimal text; null if absent or unreadable."
    )
    sgst_amount: OptionalText = Field(
        default=None, description="SGST amount as plain decimal text; null if absent or unreadable."
    )
    igst_amount: OptionalText = Field(
        default=None, description="IGST amount as plain decimal text; null if absent or unreadable."
    )
    cess_amount: OptionalText = Field(
        default=None, description="Cess amount as plain decimal text; null if absent or unreadable."
    )
    total_amount: OptionalText = Field(
        default=None, description="Invoice total as plain decimal text; null if unreadable."
    )
    line_items: list[InvoiceLineItem] = Field(default_factory=list)

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value


class PurchaseOrderExtraction(ExtractionBase):
    document_type: Literal["purchase_order"]
    line_items: list[PurchaseOrderLineItem] = Field(default_factory=list)


class GoodsReceiptExtraction(ExtractionBase):
    document_type: Literal["goods_receipt"]
    purchase_order_number: OptionalText = Field(
        default=None, description="Referenced purchase order number; null if absent or unreadable."
    )
    line_items: list[GoodsReceiptLineItem] = Field(default_factory=list)


ExtractedDocument = Annotated[
    InvoiceExtraction | PurchaseOrderExtraction | GoodsReceiptExtraction,
    Field(discriminator="document_type"),
]


class ExtractionResponse(ExtractionModel):
    """Top-level structured output envelope used by the multimodal LLM."""

    document: InvoiceExtraction | PurchaseOrderExtraction | GoodsReceiptExtraction
