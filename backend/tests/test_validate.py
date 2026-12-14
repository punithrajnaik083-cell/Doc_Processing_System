
from datetime import date
from decimal import Decimal

import pytest

from app.pipeline.validate import (
    ValidationContext,
    validate,
    decide_status,
)


def make_context(**overrides):
    values = {
        "doc_type": "Tax Invoice",
        "read_method": "text",
        "ocr_confidence": None,
        "corrected_fields": [],
        "ai_total": None,
        "rules_total": None,
        "ai_note": None,
        "today": date(2026, 11, 19),
    }
    values.update(overrides)
    return ValidationContext(**values)


def make_valid_fields(**overrides):
    fields = {
        "doc_no": "INV-001",
        "doc_date": "2026-11-19",
        "vendor_name": "ABC Traders",
        "vendor_gstin": "29ABCDE1234F1ZW",
        "buyer_name": "XYZ Traders",
        "buyer_gstin": None,
        "place_of_supply": "Karnataka",
        "subtotal": Decimal("1000.00"),
        "cgst": Decimal("90.00"),
        "sgst": Decimal("90.00"),
        "igst": Decimal("0.00"),
        "round_off": Decimal("0.00"),
        "total": Decimal("1180.00"),
    }
    fields.update(overrides)
    return fields


def test_valid_tax_invoice_has_no_flags():
    flags = validate(make_valid_fields(), make_context())
    assert flags == []


def test_empty_tax_invoice_has_five_missing_required_flags():
    flags = validate({}, make_context())

    missing = [f for f in flags if f.code == "missing_required"]

    assert len(missing) == 5
    assert decide_status(flags) == "needs_review"


def test_missing_invoice_number():
    fields = make_valid_fields(doc_no=None)

    flags = validate(fields, make_context())

    assert any(
        f.code == "missing_required" and f.field == "doc_no"
        for f in flags
    )


def test_missing_vendor_gstin():
    fields = make_valid_fields(vendor_gstin=None)

    flags = validate(fields, make_context())

    assert any(
        f.code == "missing_required" and f.field == "vendor_gstin"
        for f in flags
    )


def test_invalid_gstin_checksum():
    fields = make_valid_fields(vendor_gstin="29ABCDE1234F1Z5")

    flags = validate(fields, make_context())

    assert any(f.code == "gstin_checksum" for f in flags)



# ---------------------------------------------------------
# Additional GSTIN validation tests
# ---------------------------------------------------------

def test_gstin_invalid_format():
    fields = make_valid_fields(vendor_gstin="INVALID-GSTIN")

    flags = validate(fields, make_context())

    assert any(f.code == "gstin_format" for f in flags)


def test_gstin_invalid_state_code():
    from app.pipeline import gstin

    first14 = "96ABCDE1234F1Z"
    invalid_state_gstin = first14 + gstin.check_char(first14)

    fields = make_valid_fields(vendor_gstin=invalid_state_gstin)

    flags = validate(fields, make_context())

    assert any(f.code == "gstin_state" for f in flags)


def test_gstin_same_vendor_and_buyer():
    fields = make_valid_fields(
        buyer_gstin="29ABCDE1234F1ZW"
    )

    flags = validate(fields, make_context())

    assert any(f.code == "gstin_same" for f in flags)


def test_gstin_corrected_from_ocr():
    flags = validate(
        make_valid_fields(),
        make_context(corrected_fields=["vendor_gstin"]),
    )

    assert any(f.code == "gstin_ocr_fixed" for f in flags)


def test_gst_charged_without_vendor_gstin():
    fields = make_valid_fields(vendor_gstin=None)

    flags = validate(fields, make_context())

    assert any(f.code == "gst_without_gstin" for f in flags)


# ---------------------------------------------------------
# Date validation tests
# ---------------------------------------------------------

def test_unreadable_document_date():
    fields = make_valid_fields(doc_date=None)

    flags = validate(
        fields,
        make_context(raw_date="32/15/2026"),
    )

    assert any(f.code == "date_unreadable" for f in flags)


def test_future_document_date():
    fields = make_valid_fields(doc_date="2026-11-20")

    flags = validate(fields, make_context())

    assert any(f.code == "date_future" for f in flags)


def test_old_document_date():
    fields = make_valid_fields(doc_date="2025-11-18")

    flags = validate(fields, make_context())

    assert any(f.code == "date_old" for f in flags)


def test_document_date_before_gst_introduction():
    fields = make_valid_fields(doc_date="2017-06-30")

    flags = validate(fields, make_context())

    assert any(f.code == "date_pre_gst" for f in flags)


def test_document_date_today_is_not_future_or_old():
    fields = make_valid_fields(doc_date="2026-11-19")

    flags = validate(fields, make_context())

    assert not any(
        f.code in ("date_future", "date_old")
        for f in flags
    )


# ---------------------------------------------------------
# Amount and tax validation tests
# ---------------------------------------------------------

def test_zero_total_is_invalid():
    fields = make_valid_fields(total=Decimal("0.00"))

    flags = validate(fields, make_context())

    assert any(f.code == "total_nonpositive" for f in flags)


def test_negative_total_is_invalid():
    fields = make_valid_fields(total=Decimal("-100.00"))

    flags = validate(fields, make_context())

    assert any(f.code == "total_nonpositive" for f in flags)


def test_totals_mismatch_above_one_rupee():
    fields = make_valid_fields(total=Decimal("1181.01"))

    flags = validate(fields, make_context())

    assert any(f.code == "totals_mismatch" for f in flags)


def test_totals_difference_exactly_one_rupee_is_allowed():
    fields = make_valid_fields(total=Decimal("1181.00"))

    flags = validate(fields, make_context())

    assert not any(f.code == "totals_mismatch" for f in flags)


def test_cgst_and_sgst_unequal():
    fields = make_valid_fields(
        cgst=Decimal("90.00"),
        sgst=Decimal("91.00"),
    )

    flags = validate(fields, make_context())

    assert any(f.code == "cgst_sgst_unequal" for f in flags)


def test_igst_and_cgst_charged_together():
    fields = make_valid_fields(
        cgst=Decimal("90.00"),
        sgst=Decimal("90.00"),
        igst=Decimal("180.00"),
    )

    flags = validate(fields, make_context())

    assert any(f.code == "igst_and_cgst" for f in flags)


# ---------------------------------------------------------
# Supply type validation tests
# ---------------------------------------------------------

def test_interstate_supply_with_cgst_sgst_is_invalid():
    fields = make_valid_fields(
        place_of_supply="Karnataka (29)",
        cgst=Decimal("90.00"),
        sgst=Decimal("90.00"),
        igst=Decimal("0.00"),
    )

    # Vendor GSTIN belongs to Maharashtra (27).
    from app.pipeline.gstin import check_char

    first14 = "27ABCDE1234F1Z"
    fields["vendor_gstin"] = first14 + check_char(first14)

    flags = validate(fields, make_context())

    assert any(f.code == "supply_type" for f in flags)


def test_interstate_supply_with_igst_is_valid():
    fields = make_valid_fields(
        place_of_supply="Karnataka (29)",
        cgst=Decimal("0.00"),
        sgst=Decimal("0.00"),
        igst=Decimal("180.00"),
    )

    from app.pipeline.gstin import check_char

    first14 = "27ABCDE1234F1Z"
    fields["vendor_gstin"] = first14 + check_char(first14)

    flags = validate(fields, make_context())

    assert not any(f.code == "supply_type" for f in flags)


def test_intrastate_supply_with_igst_is_invalid():
    fields = make_valid_fields(
        place_of_supply="Karnataka",
        cgst=Decimal("0.00"),
        sgst=Decimal("0.00"),
        igst=Decimal("180.00"),
    )

    flags = validate(fields, make_context())

    assert any(f.code == "supply_type" for f in flags)


def test_intrastate_supply_with_cgst_sgst_is_valid():
    fields = make_valid_fields(
        place_of_supply="29",
        cgst=Decimal("90.00"),
        sgst=Decimal("90.00"),
        igst=Decimal("0.00"),
    )

    flags = validate(fields, make_context())

    assert not any(f.code == "supply_type" for f in flags)


# ---------------------------------------------------------
# Tax rate validation tests
# ---------------------------------------------------------

def test_normal_18_percent_tax_rate_is_valid():
    fields = make_valid_fields(
        subtotal=Decimal("1000.00"),
        cgst=Decimal("90.00"),
        sgst=Decimal("90.00"),
        total=Decimal("1180.00"),
    )

    flags = validate(fields, make_context())

    assert not any(f.code == "tax_rate_unusual" for f in flags)


def test_unusual_14_2_percent_tax_rate():
    fields = make_valid_fields(
        subtotal=Decimal("1000.00"),
        cgst=Decimal("71.00"),
        sgst=Decimal("71.00"),
        total=Decimal("1142.00"),
    )

    flags = validate(fields, make_context())

    assert any(f.code == "tax_rate_unusual" for f in flags)


def test_12_percent_rate_before_retirement_date():
    fields = make_valid_fields(
        doc_date="2025-09-21",
        subtotal=Decimal("1000.00"),
        cgst=Decimal("60.00"),
        sgst=Decimal("60.00"),
        total=Decimal("1120.00"),
    )

    flags = validate(fields, make_context())

    assert not any(f.code == "tax_rate_retired" for f in flags)


def test_12_percent_rate_on_retirement_date():
    fields = make_valid_fields(
        doc_date="2025-09-22",
        subtotal=Decimal("1000.00"),
        cgst=Decimal("60.00"),
        sgst=Decimal("60.00"),
        total=Decimal("1120.00"),
    )

    flags = validate(fields, make_context())

    assert any(f.code == "tax_rate_retired" for f in flags)


def test_28_percent_rate_on_retirement_date():
    fields = make_valid_fields(
        doc_date="2025-09-22",
        subtotal=Decimal("1000.00"),
        cgst=Decimal("140.00"),
        sgst=Decimal("140.00"),
        total=Decimal("1280.00"),
    )

    flags = validate(fields, make_context())

    assert any(f.code == "tax_rate_retired" for f in flags)


# ---------------------------------------------------------
# Document number format tests
# ---------------------------------------------------------

def test_normal_document_number_format():
    fields = make_valid_fields(doc_no="INV-2026/001")

    flags = validate(fields, make_context())

    assert not any(f.code == "docno_format" for f in flags)


def test_document_number_too_long():
    fields = make_valid_fields(doc_no="INV-2026-123456789")

    flags = validate(fields, make_context())

    assert any(f.code == "docno_format" for f in flags)


def test_document_number_with_invalid_characters():
    fields = make_valid_fields(doc_no="INV#2026")

    flags = validate(fields, make_context())

    assert any(f.code == "docno_format" for f in flags)


# ---------------------------------------------------------
# Duplicate validation tests
# ---------------------------------------------------------

def test_duplicate_invoice_is_error():
    flags = validate(
        make_valid_fields(),
        make_context(duplicate_of="previous_invoice.pdf"),
    )

    assert any(f.code == "duplicate_invoice" for f in flags)


def test_no_duplicate_invoice_has_no_flag():
    flags = validate(make_valid_fields(), make_context())

    assert not any(f.code == "duplicate_invoice" for f in flags)


def test_duplicate_file_is_warning():
    flags = validate(
        make_valid_fields(),
        make_context(same_file_as="old_upload.pdf"),
    )

    assert any(f.code == "duplicate_file" for f in flags)


def test_no_duplicate_file_has_no_flag():
    flags = validate(make_valid_fields(), make_context())

    assert not any(f.code == "duplicate_file" for f in flags)


# ---------------------------------------------------------
# OCR confidence tests
# ---------------------------------------------------------

def test_low_ocr_confidence():
    flags = validate(
        make_valid_fields(),
        make_context(read_method="ocr", ocr_confidence=50.0),
    )

    assert any(f.code == "low_ocr_confidence" for f in flags)


def test_high_ocr_confidence():
    flags = validate(
        make_valid_fields(),
        make_context(read_method="ocr", ocr_confidence=90.0),
    )

    assert not any(f.code == "low_ocr_confidence" for f in flags)


def test_ocr_confidence_exactly_65_is_allowed():
    flags = validate(
        make_valid_fields(),
        make_context(read_method="ocr", ocr_confidence=65.0),
    )

    assert not any(f.code == "low_ocr_confidence" for f in flags)


def test_low_confidence_without_ocr_is_ignored():
    flags = validate(
        make_valid_fields(),
        make_context(read_method="text", ocr_confidence=40.0),
    )

    assert not any(f.code == "low_ocr_confidence" for f in flags)


# ---------------------------------------------------------
# AI and rules disagreement tests
# ---------------------------------------------------------

def test_ai_and_rules_totals_disagree():
    flags = validate(
        make_valid_fields(),
        make_context(
            ai_total=Decimal("1180.00"),
            rules_total=Decimal("1182.00"),
        ),
    )

    assert any(f.code == "engines_disagree" for f in flags)


def test_ai_and_rules_totals_agree():
    flags = validate(
        make_valid_fields(),
        make_context(
            ai_total=Decimal("1180.00"),
            rules_total=Decimal("1180.50"),
        ),
    )

    assert not any(f.code == "engines_disagree" for f in flags)


def test_ai_and_rules_difference_exactly_one_rupee():
    flags = validate(
        make_valid_fields(),
        make_context(
            ai_total=Decimal("1180.00"),
            rules_total=Decimal("1181.00"),
        ),
    )

    assert not any(f.code == "engines_disagree" for f in flags)


# ---------------------------------------------------------
# AI note tests
# ---------------------------------------------------------

def test_ai_note_creates_information_flag():
    flags = validate(
        make_valid_fields(),
        make_context(ai_note="Please review the extracted invoice total."),
    )

    assert any(f.code == "ai_note" and f.level == "info" for f in flags)


def test_empty_ai_note_does_not_create_flag():
    flags = validate(
        make_valid_fields(),
        make_context(ai_note="   "),
    )

    assert not any(f.code == "ai_note" for f in flags)


# ---------------------------------------------------------
# Document status tests
# ---------------------------------------------------------

def test_document_with_error_needs_review():
    flags = validate(
        make_valid_fields(total=Decimal("0.00")),
        make_context(),
    )

    assert decide_status(flags) == "needs_review"


def test_document_with_only_warning_is_valid():
    flags = validate(
        make_valid_fields(),
        make_context(
            same_file_as="old_upload.pdf",
        ),
    )

    assert decide_status(flags) == "valid"


def test_document_with_no_flags_is_valid():
    flags = validate(make_valid_fields(), make_context())

    assert decide_status(flags) == "valid"

def test_delivery_challan_skips_gst_validation():
    fields = {
        "doc_no": "DC-001",
        "doc_date": "2026-11-20",
        "vendor_name": "Test Supplier",
    }

    ctx = make_context(doc_type="Delivery Challan")

    flags = validate(fields, ctx)

    codes = [flag.code for flag in flags]

    assert "missing_required" not in codes
    assert "gstin_format" not in codes
    assert "gstin_checksum" not in codes
    assert "totals_mismatch" not in codes


def test_shipping_document_required_fields():
    fields = {
        "tracking_number": "TRK-2026-001",
        "transporter": "Test Transport",
    }

    ctx = make_context(doc_type="Shipping Document")

    flags = validate(fields, ctx)

    codes = [flag.code for flag in flags]

    assert "missing_required" not in codes
    assert "gstin_format" not in codes


def test_purchase_order_skips_gst_validation():
    fields = {
        "doc_no": "PO-001",
        "doc_date": "2026-11-20",
        "total": 5000,
    }

    ctx = make_context(doc_type="Purchase Order")

    flags = validate(fields, ctx)

    codes = [flag.code for flag in flags]

    assert "gstin_format" not in codes
    assert "gstin_checksum" not in codes

# ---------------------------------------------------------
# Bank statement validation tests
# ---------------------------------------------------------

def make_bank_context(**overrides):
    values = {
        "doc_type": "Bank Statement",
        "read_method": "text",
        "ocr_confidence": None,
        "corrected_fields": [],
        "ai_total": None,
        "rules_total": None,
        "ai_note": None,
        "today": date(2026, 11, 19),
        "bank_statement": {
            "account_holder": "ABC Traders",
            "account_number": "1234567890",
            "statement_period_start": "01/11/2026",
            "statement_period_end": "30/11/2026",
            "opening_balance": 10000,
            "closing_balance": 10500,
            "transactions": [
                {
                    "transaction_date": "05/11/2026",
                    "description": "Customer payment",
                    "debit": None,
                    "credit": 2000,
                    "balance": 12000,
                },
                {
                    "transaction_date": "10/11/2026",
                    "description": "Supplier payment",
                    "debit": 1500,
                    "credit": None,
                    "balance": 10500,
                },
            ],
        },
    }
    values.update(overrides)
    return ValidationContext(**values)


def test_valid_bank_statement_has_no_flags():
    flags = validate(
        {"doc_date": "2026-11-19"},
        make_bank_context(),
    )

    assert flags == []


def test_invalid_bank_transaction_date():
    bank = make_bank_context().bank_statement.copy()
    bank["transactions"] = [
        {
            "transaction_date": "31/02/2026",
            "debit": 100,
            "credit": None,
            "balance": 9900,
        }
    ]

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_transaction_date_invalid"
        for f in flags
    )
    assert decide_status(flags) == "needs_review"


def test_bank_closing_balance_mismatch():
    bank = make_bank_context().bank_statement.copy()
    bank["closing_balance"] = 9999.99

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_closing_balance_mismatch"
        for f in flags
    )


def test_bank_running_balance_mismatch():
    bank = make_bank_context().bank_statement.copy()
    bank["transactions"][0]["balance"] = 11500

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_running_balance_mismatch"
        for f in flags
    )


def test_bank_negative_transaction_amount():
    bank = make_bank_context().bank_statement.copy()
    bank["transactions"][0]["credit"] = -2000

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_transaction_negative_amount"
        for f in flags
    )


def test_invalid_numeric_amount_is_flagged():
    fields = make_valid_fields(subtotal="ABC")

    flags = validate(fields, make_context())

    assert any(
        f.code == "amount_invalid" and f.field == "subtotal"
        for f in flags
    )

    assert decide_status(flags) == "needs_review"

def test_negative_subtotal_is_invalid():
    fields = make_valid_fields(subtotal=Decimal("-1000.00"))

    flags = validate(fields, make_context())

    assert any(
        f.code == "amount_negative" and f.field == "subtotal"
        for f in flags
    )

    assert decide_status(flags) == "needs_review"

def test_credit_note_skips_gst_supply_and_tax_rate_checks():
    fields = make_valid_fields(
        vendor_gstin="29ABCDE1234F1ZW",
        buyer_gstin="27ABCDE1234F1ZW",
        place_of_supply="Maharashtra",
        cgst=Decimal("90.00"),
        sgst=Decimal("90.00"),
        igst=Decimal("0.00"),
    )

    flags = validate(fields, make_context(doc_type="Credit Note"))

    gst_specific_codes = {
        "supply_type",
        "tax_rate_unusual",
        "tax_rate_retired",
        "cgst_sgst_unequal",
        "igst_and_cgst",
    }

    assert not any(f.code in gst_specific_codes for f in flags)


def test_debit_note_skips_gst_supply_and_tax_rate_checks():
    fields = make_valid_fields(
        vendor_gstin="29ABCDE1234F1ZW",
        buyer_gstin="27ABCDE1234F1ZW",
        place_of_supply="Maharashtra",
        cgst=Decimal("90.00"),
        sgst=Decimal("90.00"),
        igst=Decimal("0.00"),
    )

    flags = validate(fields, make_context(doc_type="Debit Note"))

    gst_specific_codes = {
        "supply_type",
        "tax_rate_unusual",
        "tax_rate_retired",
        "cgst_sgst_unequal",
        "igst_and_cgst",
    }

    assert not any(f.code in gst_specific_codes for f in flags)

def test_invalid_calendar_date_is_unreadable():
    fields = make_valid_fields(doc_date=None)

    flags = validate(
        fields,
        make_context(raw_date="31/02/2026"),
    )

    assert any(
        f.code == "date_unreadable" and f.field == "doc_date"
        for f in flags
    )

    assert decide_status(flags) == "needs_review"

def test_document_number_with_only_spaces_is_missing():
    fields = make_valid_fields(doc_no="   ")

    flags = validate(fields, make_context())

    assert any(
        f.code == "missing_required" and f.field == "doc_no"
        for f in flags
    )

def test_missing_ocr_confidence_does_not_crash():
    flags = validate(
        make_valid_fields(),
        make_context(read_method="ocr", ocr_confidence=None),
    )

    assert not any(
        f.code == "low_ocr_confidence"
        for f in flags
    )

def test_bank_missing_statement_start_date():
    bank = make_bank_context().bank_statement.copy()
    bank["statement_period_start"] = None

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_statement_period_invalid"
        and f.field == "statement_period_start"
        for f in flags
    )

    assert decide_status(flags) == "needs_review"

def test_bank_missing_opening_balance():
    bank = make_bank_context().bank_statement.copy()
    bank["opening_balance"] = None

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_opening_balance_missing"
        for f in flags
    )

    assert decide_status(flags) == "needs_review"

def test_bank_missing_closing_balance():
    bank = make_bank_context().bank_statement.copy()
    bank["closing_balance"] = None

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_closing_balance_missing"
        for f in flags
    )

    assert decide_status(flags) == "needs_review"

def test_bank_missing_transactions():
    bank = make_bank_context().bank_statement.copy()
    bank["transactions"] = []

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_transactions_missing"
        for f in flags
    )

    assert decide_status(flags) == "needs_review"
def test_bank_invalid_transaction_structure():
    bank = make_bank_context().bank_statement.copy()
    bank["transactions"] = ["invalid transaction"]

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_transaction_invalid"
        for f in flags
    )

    assert decide_status(flags) == "needs_review"

def test_bank_transaction_missing_amount():
    bank = make_bank_context().bank_statement.copy()
    bank["transactions"] = [
        {
            "transaction_date": "05/11/2026",
            "description": "Customer payment",
            "debit": None,
            "credit": None,
            "balance": 10000,
        }
    ]

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_transaction_amount_missing"
        for f in flags
    )

    assert decide_status(flags) == "needs_review"

def test_bank_invalid_opening_balance():
    bank = make_bank_context().bank_statement.copy()
    bank["opening_balance"] = "invalid"

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_opening_balance_invalid"
        for f in flags
    )

    assert decide_status(flags) == "needs_review"

def test_bank_invalid_closing_balance():
    bank = make_bank_context().bank_statement.copy()
    bank["closing_balance"] = "invalid"

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_closing_balance_invalid"
        for f in flags
    )

    assert decide_status(flags) == "needs_review"

def test_bank_statement_period_start_after_end():
    bank = make_bank_context().bank_statement.copy()
    bank["statement_period_start"] = "30/11/2026"
    bank["statement_period_end"] = "01/11/2026"

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_statement_period_invalid"
        and f.field == "statement_period_start"
        for f in flags
    )

    assert decide_status(flags) == "needs_review"
    assert not any(
        f.code == "bank_closing_balance_mismatch"
        for f in flags
    )

def test_bank_transaction_outside_statement_period():
    bank = make_bank_context().bank_statement.copy()
    bank["transactions"] = [
        {
            "transaction_date": "01/12/2026",
            "description": "Customer payment",
            "debit": None,
            "credit": 100,
            "balance": 10100,
        }
    ]

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_transaction_outside_period"
        for f in flags
    )

    assert decide_status(flags) == "needs_review"

def test_bank_transaction_cannot_have_both_debit_and_credit():
    bank = make_bank_context().bank_statement.copy()
    bank["transactions"] = [
        {
            "transaction_date": "05/11/2026",
            "description": "Invalid transaction",
            "debit": 500,
            "credit": 1000,
            "balance": 10500,
        }
    ]

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_transaction_debit_credit_conflict"
        for f in flags
    )

    assert decide_status(flags) == "needs_review"

def test_bank_invalid_transaction_amount():
    bank = make_bank_context().bank_statement.copy()
    bank["transactions"] = [
        {
            "transaction_date": "05/11/2026",
            "description": "Customer payment",
            "debit": "invalid",
            "credit": None,
            "balance": 10000,
        }
    ]

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_transaction_amount_invalid"
        for f in flags
    )

    assert decide_status(flags) == "needs_review"

def test_bank_invalid_running_balance():
    bank = make_bank_context().bank_statement.copy()
    bank["transactions"] = [
        {
            "transaction_date": "05/11/2026",
            "description": "Customer payment",
            "debit": None,
            "credit": 2000,
            "balance": "invalid",
        }
    ]

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_transaction_balance_invalid"
        for f in flags
    )

    assert decide_status(flags) == "needs_review"

def test_bank_missing_transaction_date():
    bank = make_bank_context().bank_statement.copy()
    bank["transactions"] = [
        {
            "transaction_date": None,
            "description": "Customer payment",
            "debit": None,
            "credit": 2000,
            "balance": 12000,
        }
    ]

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_transaction_date_invalid"
        for f in flags
    )

    assert decide_status(flags) == "needs_review"

def test_bank_transaction_before_statement_period():
    bank = make_bank_context().bank_statement.copy()
    bank["transactions"] = [
        {
            "transaction_date": "31/10/2026",
            "description": "Customer payment",
            "debit": None,
            "credit": 2000,
            "balance": 12000,
        }
    ]

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_transaction_outside_period"
        for f in flags
    )

    assert decide_status(flags) == "needs_review"

def test_bank_missing_statement_end_date():
    bank = make_bank_context().bank_statement.copy()
    bank["statement_period_end"] = None

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_statement_period_invalid"
        and f.field == "statement_period_end"
        for f in flags
    )

    assert decide_status(flags) == "needs_review"

def test_bank_invalid_statement_start_date():
    bank = make_bank_context().bank_statement.copy()
    bank["statement_period_start"] = "31/02/2026"

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_statement_period_invalid"
        and f.field == "statement_period_start"
        for f in flags
    )

    assert decide_status(flags) == "needs_review"

def test_bank_invalid_statement_end_date():
    bank = make_bank_context().bank_statement.copy()
    bank["statement_period_end"] = "31/02/2026"

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_statement_period_invalid"
        and f.field == "statement_period_end"
        for f in flags
    )

    assert decide_status(flags) == "needs_review"

def test_bank_transaction_zero_amounts():
    bank = make_bank_context().bank_statement.copy()
    bank["transactions"] = [
        {
            "transaction_date": "05/11/2026",
            "description": "Invalid zero transaction",
            "debit": 0,
            "credit": 0,
            "balance": 10000,
        }
    ]

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_transaction_amount_missing"
        for f in flags
    )

    assert decide_status(flags) == "needs_review"

def test_bank_statement_missing_extraction_data_needs_review():
    flags = validate(
        {"doc_date": "2026-11-30"},
        make_context(
            doc_type="Bank Statement",
            bank_statement=None,
        ),
    )

    assert any(
        f.code == "bank_statement_period_invalid"
        for f in flags
    )
    assert any(
        f.code == "bank_transactions_missing"
        for f in flags
    )
    assert decide_status(flags) == "needs_review"

def test_bank_closing_balance_mismatch_is_error():
    bank = make_bank_context().bank_statement.copy()
    bank["closing_balance"] = 10499.00

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert any(
        f.code == "bank_closing_balance_mismatch"
        for f in flags
    )
    assert decide_status(flags) == "needs_review"

def test_bank_running_balance_mismatch_is_error():
    bank = make_bank_context().bank_statement.copy()
    bank["transactions"] = [
        {
            "transaction_date": "05/11/2026",
            "description": "Test debit",
            "debit": 500,
            "credit": 0,
            "balance": 9600,
        }
    ]

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank)
    )

    assert any(
        f.code == "bank_running_balance_mismatch"
        for f in flags
    )
    assert decide_status(flags) == "needs_review"

def test_bank_missing_transaction_amount_skips_reconciliation():
    bank = make_bank_context().bank_statement.copy()
    bank["transactions"] = [
        {
            "transaction_date": "05/11/2026",
            "description": "Incomplete transaction",
            "debit": None,
            "credit": None,
            "balance": 10000,
        }
    ]

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank)
    )

    assert any(
        f.code == "bank_transaction_amount_missing"
        for f in flags
    )
    assert not any(
        f.code == "bank_closing_balance_mismatch"
        for f in flags
    )
    assert decide_status(flags) == "needs_review"

def test_bank_invalid_transaction_amount_skips_reconciliation():
    bank = make_bank_context().bank_statement.copy()
    bank["transactions"] = [
        {
            "transaction_date": "05/11/2026",
            "description": "Invalid debit",
            "debit": "abc",
            "credit": None,
            "balance": 9000,
        }
    ]

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank)
    )

    assert any(
        f.code == "bank_transaction_amount_invalid"
        for f in flags
    )
    assert not any(
        f.code == "bank_closing_balance_mismatch"
        for f in flags
    )
    assert not any(
        f.code == "bank_running_balance_mismatch"
        for f in flags
    )
    assert decide_status(flags) == "needs_review"

def test_bank_missing_running_balance_uses_calculated_balance():
    bank = make_bank_context().bank_statement.copy()
    bank["opening_balance"] = 10000
    bank["closing_balance"] = 8500
    bank["transactions"] = [
        {
            "transaction_date": "05/11/2026",
            "description": "First debit",
            "debit": 1000,
            "credit": None,
            "balance": None,
        },
        {
            "transaction_date": "10/11/2026",
            "description": "Second debit",
            "debit": 500,
            "credit": None,
            "balance": 8500,
        },
    ]

    flags = validate(
        {"doc_date": "2026-11-30"},
        make_bank_context(bank_statement=bank),
    )

    assert not any(
        f.code == "bank_running_balance_mismatch"
        for f in flags
    )

    assert not any(
        f.code == "bank_closing_balance_mismatch"
        for f in flags
    )    
