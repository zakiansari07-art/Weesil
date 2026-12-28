from finguard.pii.redaction import anonymize_text


def test_indian_pii_is_redacted_and_business_fields_are_preserved() -> None:
    text = (
        "PAN: ABCDE1234F; Aadhaar: 1234 5678 9012; bank account 123456789012; "
        "phone +91 98765 43210; email ravi@example.com; address 12 MG Road; "
        "GSTIN 27ABCDE1234F1Z5; invoice INV-001; total INR 1000.00"
    )
    result = anonymize_text(
        text,
        preserve=["27ABCDE1234F1Z5", "INV-001", "1000.00", "INR"],
    )
    assert "PAN: ABCDE1234F" not in result.text and "PAN: [REDACTED]" in result.text
    assert "1234 5678 9012" not in result.text
    assert "123456789012" not in result.text
    assert "+91 98765 43210" not in result.text
    assert "ravi@example.com" not in result.text
    assert "12 MG Road" not in result.text
    assert "27ABCDE1234F1Z5" in result.text
    assert "INV-001" in result.text
    assert "1000.00" in result.text
    assert {
        "IN_PAN",
        "IN_AADHAAR",
        "IN_BANK_ACCOUNT",
        "IN_PHONE",
        "EMAIL_ADDRESS",
        "IN_ADDRESS",
    } <= set(result.entity_types)


def test_protect_business_fields_keeps_gstin_document_numbers_dates_and_amounts() -> None:
    text = (
        "TAX INVOICE\nGSTIN: 27ABCDE1234F1Z5\nInvoice No: INV-2026-1042\n"
        "Invoice Date: 18/12/2026\nSubtotal: INR 10,000.00\nCGST: INR 900.00\n"
        "Total Amount: INR 11,800.00\nContact: ravi@example.com\n"
        "Personal PAN: ABCDE1234F\nPhone: +91 98765 43210\n"
        "Address: 12 MG Road\nBank account 123456789012"
    )
    result = anonymize_text(text, protect_business_fields=True)

    assert "27ABCDE1234F1Z5" in result.text
    assert "INV-2026-1042" in result.text
    assert "18/12/2026" in result.text
    assert "INR 10,000.00" in result.text
    assert "INR 900.00" in result.text
    assert "INR 11,800.00" in result.text
    assert "ravi@example.com" not in result.text
    assert "Personal PAN: [REDACTED]" in result.text
    assert "+91 98765 43210" not in result.text
    assert "12 MG Road" not in result.text
    assert "123456789012" not in result.text
    assert {"IN_PAN", "IN_PHONE", "IN_ADDRESS", "IN_BANK_ACCOUNT", "EMAIL_ADDRESS"} <= set(
        result.entity_types
    )


def test_unmatched_amount_like_value_is_not_redacted() -> None:
    result = anonymize_text(
        "Invoice total INR 10,000.00; phone: 98765 43210; GSTIN 27ABCDE1234F1Z5",
        preserve=["10000.00", "27ABCDE1234F1Z5"],
    )
    assert "INR 10,000.00" in result.text
    assert "98765 43210" not in result.text
    assert "27ABCDE1234F1Z5" in result.text
