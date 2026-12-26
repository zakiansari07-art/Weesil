"""Map validated extraction models to existing form fields and line items."""

import json
from decimal import Decimal, InvalidOperation

from finguard.extraction.schemas import (
    ExtractedDocument,
    GoodsReceiptLineItem,
    InvoiceExtraction,
    InvoiceLineItem,
    PurchaseOrderExtraction,
    PurchaseOrderLineItem,
)

FORM_FIELDS = (
    "document_type",
    "document_number",
    "document_date",
    "vendor_name",
    "vendor_gstin",
    "purchase_order_number",
    "currency",
    "subtotal",
    "tax_amount",
    "cgst_amount",
    "sgst_amount",
    "igst_amount",
    "cess_amount",
    "total_amount",
    "line_description",
    "quantity",
    "unit_price",
    "received_quantity",
    "line_items",
)


def _decimal_text(value: str | None, *, money: bool) -> str | None:
    if value is None:
        return None
    cleaned = (
        value.replace(",", "")
        .replace("₹", "")
        .replace("INR", "")
        .replace("Rs.", "")
        .replace("Rs", "")
        .strip()
    )
    if not cleaned:
        return None
    try:
        amount = Decimal(cleaned)
    except InvalidOperation:
        return None
    if not amount.is_finite():
        return None
    if money:
        return f"{amount:.2f}"
    return format(amount.normalize(), "f")


def _money(value: str | None) -> str | None:
    return _decimal_text(value, money=True)


def _quantity(value: str | None) -> str | None:
    return _decimal_text(value, money=False)


def _invoice_line_item(line: InvoiceLineItem | PurchaseOrderLineItem) -> dict[str, str | None]:
    return {
        "item_code": line.item_code,
        "description": line.description,
        "quantity": _quantity(line.quantity),
        "unit_price": _money(line.unit_price),
        "amount": _money(line.amount),
    }


def _grn_line_item(line: GoodsReceiptLineItem) -> dict[str, str | None]:
    received = _quantity(line.received_quantity)
    return {
        "item_code": line.item_code,
        "description": line.description,
        "quantity": received,
        "received_quantity": received,
    }


def to_normalized_data(
    document: ExtractedDocument,
) -> tuple[dict[str, str | None], dict[str, float | None]]:
    data: dict[str, str | None] = {field: None for field in FORM_FIELDS}
    data.update(
        {
            "document_type": document.document_type,
            "document_number": document.document_number,
            "document_date": document.document_date,
            "vendor_name": document.vendor_name,
            "vendor_gstin": document.vendor_gstin,
        }
    )

    if isinstance(document, InvoiceExtraction):
        invoice_items = [_invoice_line_item(line) for line in document.line_items]
        data.update(
            {
                "purchase_order_number": document.purchase_order_number,
                "currency": document.currency,
                "subtotal": _money(document.subtotal),
                "tax_amount": _money(document.tax_amount),
                "cgst_amount": _money(document.cgst_amount),
                "sgst_amount": _money(document.sgst_amount),
                "igst_amount": _money(document.igst_amount),
                "cess_amount": _money(document.cess_amount),
                "total_amount": _money(document.total_amount),
                "line_items": json.dumps(invoice_items, ensure_ascii=False),
            }
        )
        if document.line_items:
            first_invoice = document.line_items[0]
            data.update(
                {
                    "line_description": first_invoice.description,
                    "quantity": _quantity(first_invoice.quantity),
                    "unit_price": _money(first_invoice.unit_price),
                }
            )
    elif isinstance(document, PurchaseOrderExtraction):
        order_items = [_invoice_line_item(line) for line in document.line_items]
        data.update({"line_items": json.dumps(order_items, ensure_ascii=False)})
        if document.line_items:
            first_order = document.line_items[0]
            data.update(
                {
                    "line_description": first_order.description,
                    "quantity": _quantity(first_order.quantity),
                    "unit_price": _money(first_order.unit_price),
                }
            )
    else:
        receipt_items = [_grn_line_item(line) for line in document.line_items]
        data.update(
            {
                "purchase_order_number": document.purchase_order_number,
                "line_items": json.dumps(receipt_items, ensure_ascii=False),
            }
        )
        if document.line_items:
            first_receipt = document.line_items[0]
            received = _quantity(first_receipt.received_quantity)
            data.update(
                {
                    "line_description": first_receipt.description,
                    "quantity": received,
                    "received_quantity": received,
                }
            )

    confidence: dict[str, float | None] = {field: None for field in FORM_FIELDS}
    return data, confidence
