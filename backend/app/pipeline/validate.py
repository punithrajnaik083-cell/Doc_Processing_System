
"""Pure validation engine for extracted business documents."""

import re
from dataclasses import dataclass, field as dc_field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Optional

from app.pipeline import gstin


ZERO = Decimal("0")
ONE = Decimal("1.00")
HALF = Decimal("0.50")
CENT = Decimal("0.01")

# Required fields depend on the document type.

REQUIRED_FIELDS = {
    "Tax Invoice": [
        "doc_no", "doc_date", "vendor_name", "vendor_gstin", "total"
    ],
    "Invoice": [
        "doc_no", "doc_date", "vendor_name", "total"
    ],
    "Credit Note": [
        "doc_no", "doc_date", "vendor_name", "total"
    ],
    "Debit Note": [
        "doc_no", "doc_date", "vendor_name", "total"
    ],
    "Receipt": [
        "doc_date", "vendor_name", "total"
    ],
    "Quotation": [
        "doc_date", "vendor_name", "total"
    ],
    "Purchase Order": [
        "doc_no", "doc_date", "total"
    ],
    "Delivery Challan": [
        "doc_no", "doc_date"
    ],
    "Bank Statement": [
        "doc_date"
    ],
    "Shipping Document": [
        "tracking_number", "transporter"
    ],
}


# Documents that use the existing GST invoice validation rules.
GST_VALIDATION_TYPES = {"Tax Invoice", "Invoice"}

ALLOWED_TAX_RATES = [
    Decimal(value)
    for value in ("0", "0.1", "0.25", "1.5", "3", "5", "6", "12", "18", "28", "40")
]


@dataclass
class Flag:
    level: str
    code: str
    field: Optional[str]
    message: str


@dataclass
class ValidationContext:
    doc_type: str
    read_method: Optional[str] = None
    ocr_confidence: Optional[float] = None
    corrected_fields: list[str] = dc_field(default_factory=list)
    ai_total: Optional[Decimal] = None
    rules_total: Optional[Decimal] = None
    ai_note: Optional[str] = None
    today: date = dc_field(default_factory=date.today)
    duplicate_of: Optional[str] = None
    same_file_as: Optional[str] = None
    raw_date: Optional[str] = None


def _decimal(value) -> Optional[Decimal]:
    """Safely convert a value to Decimal."""
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None


def _date(value) -> Optional[date]:
    """Convert supported date values into date objects."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None
    return None


def _money(value) -> str:
    """Format an amount using Indian digit grouping."""
    amount = _decimal(value)
    if amount is None:
        amount = ZERO

    sign = "-" if amount < ZERO else ""
    formatted = f"{abs(amount):.2f}"
    whole, decimal_part = formatted.split(".")

    if len(whole) > 3:
        last_three = whole[-3:]
        remaining = whole[:-3]
        groups = []

        while len(remaining) > 2:
            groups.insert(0, remaining[-2:])
            remaining = remaining[:-2]

        if remaining:
            groups.insert(0, remaining)

        whole = ",".join(groups + [last_three])

    return f"{sign}\u20b9{whole}.{decimal_part}"


def _add(flags, level, code, field_name, message):
    flags.append(
        Flag(
            level=level,
            code=code,
            field=field_name,
            message=message,
        )
    )


def _gstin_state(value) -> Optional[str]:
    """Return a valid GSTIN state code."""
    if not value:
        return None

    result = gstin.check_gstin(str(value))
    if not result.format_ok or result.state_name is None:
        return None

    return result.state_code


def _place_of_supply_code(value) -> Optional[str]:
    """Resolve a place of supply from a state name or two-digit code."""
    if not value:
        return None

    text = str(value).strip()

    # Handle values such as Karnataka (29).
    match = re.search(r"\((\d{2})\)\s*$", text)
    if match:
        code = match.group(1)
        return code if code in gstin.STATES else None

    # Handle a value consisting only of a state code.
    if re.fullmatch(r"\d{2}", text):
        return text if text in gstin.STATES else None

    # Handle state names, ignoring case and surrounding whitespace.
    normalized = text.casefold()

    for code, state_name in gstin.STATES.items():
        if normalized == state_name.casefold():
            return code

    return None


def validate(fields: dict, ctx: ValidationContext) -> list[Flag]:
    """
    Validate extracted document fields.

    This function is pure:
    - No database access.
    - No AI calls.
    - No file access.
    - No changes to the input dictionary.
    """
    fields = fields or {}
    flags: list[Flag] = []

    # ---------------------------------------------------------
    # 1. Required fields
    # ---------------------------------------------------------
    required = REQUIRED_FIELDS.get(ctx.doc_type, [])

    for name in required:
        value = fields.get(name)

        if value is None or (isinstance(value, str) and not value.strip()):
            _add(
                flags,
                "error",
                "missing_required",
                name,
                f"Required field '{name}' is missing.",
            )
        
        # Non-invoice documents skip invoice-specific GST and tax checks.
        if ctx.doc_type not in GST_VALIDATION_TYPES:

            # Generic date validation
            doc_date = _date(fields.get("doc_date"))

            if ctx.raw_date and doc_date is None:
                _add(
                    flags,
                    "error",
                    "date_unreadable",
                    "doc_date",
                    f"The document date '{ctx.raw_date}' could not be interpreted as a valid date.",
                )

            if doc_date:
                if doc_date > ctx.today:
                    _add(
                        flags,
                        "error",
                        "date_future",
                        "doc_date",
                        f"The document date {doc_date.isoformat()} is in the future.",
                    )

                if (ctx.today - doc_date).days > 365:
                    _add(
                        flags,
                        "warning",
                        "date_old",
                        "doc_date",
                        f"The document date {doc_date.isoformat()} is more than 365 days old.",
                    )

            # Duplicate document check
            if ctx.duplicate_of:
                _add(
                    flags,
                    "error",
                    "duplicate_invoice",
                    "doc_no",
                    f"This document appears to duplicate an earlier document: {ctx.duplicate_of}.",
                )

            if ctx.same_file_as:
                _add(
                    flags,
                    "warning",
                    "duplicate_file",
                    None,
                    f"This file has already been uploaded as '{ctx.same_file_as}'.",
                )

            # OCR confidence
            if (
                ctx.read_method
                and "ocr" in ctx.read_method.lower()
                and ctx.ocr_confidence is not None
                and float(ctx.ocr_confidence) < 65
            ):
                _add(
                    flags,
                    "warning",
                    "low_ocr_confidence",
                    None,
                    f"OCR confidence is {float(ctx.ocr_confidence):.2f}%, below the 65% threshold.",
                )

            # AI note
            if ctx.ai_note and ctx.ai_note.strip():
                _add(
                    flags,
                    "info",
                    "ai_note",
                    None,
                    f"AI review note: {ctx.ai_note.strip()}",
                )

            return flags
    

    # ---------------------------------------------------------
    # 2. GSTIN validation
    # ---------------------------------------------------------
    vendor_gstin = fields.get("vendor_gstin")
    buyer_gstin = fields.get("buyer_gstin")

    vendor_gstin = str(vendor_gstin).strip().upper() if vendor_gstin else None
    buyer_gstin = str(buyer_gstin).strip().upper() if buyer_gstin else None

    gst_fields = [
        ("vendor_gstin", vendor_gstin),
        ("buyer_gstin", buyer_gstin),
    ]

    for field_name, value in gst_fields:
        if not value:
            continue

        result = gstin.check_gstin(value)

        if not result.format_ok:
            _add(
                flags,
                "error",
                "gstin_format",
                field_name,
                f"The {field_name.replace('_', ' ')} '{value}' has an invalid GSTIN format.",
            )
            continue

        if result.state_name is None:
            _add(
                flags,
                "error",
                "gstin_state",
                field_name,
                f"The state code '{result.state_code}' in {field_name.replace('_', ' ')} is not valid.",
            )

        if not result.checksum_ok:
            _add(
                flags,
                "error",
                "gstin_checksum",
                field_name,
                f"The checksum of {field_name.replace('_', ' ')} '{value}' is invalid.",
            )

    # GST charged but vendor GSTIN is missing.
    tax_fields = ("cgst", "sgst", "igst")
    tax_values = {
        name: _decimal(fields.get(name)) or ZERO
        for name in tax_fields
    }

    if any(amount > ZERO for amount in tax_values.values()) and not vendor_gstin:
        _add(
            flags,
            "error",
            "gst_without_gstin",
            "vendor_gstin",
            "GST has been charged, but the vendor GSTIN is missing.",
        )

    if vendor_gstin and buyer_gstin:
        if re.sub(r"\W", "", vendor_gstin) == re.sub(r"\W", "", buyer_gstin):
            _add(
                flags,
                "error",
                "gstin_same",
                "buyer_gstin",
                "The vendor GSTIN and buyer GSTIN are the same.",
            )

    # The existing extraction pipeline records corrected field names
    # for AI corrections and repaired GSTIN values for rules corrections.
    corrected = {str(value).upper() for value in ctx.corrected_fields}

    for field_name, value in gst_fields:
        if value and (
            field_name.upper() in corrected
            or value in corrected
        ):
            _add(
                flags,
                "warning",
                "gstin_ocr_fixed",
                field_name,
                f"The {field_name.replace('_', ' ')} was corrected from possible OCR character errors.",
            )

    # ---------------------------------------------------------
    # 3. Date validation
    # ---------------------------------------------------------
    doc_date = _date(fields.get("doc_date"))

    if ctx.raw_date and doc_date is None:
        _add(
            flags,
            "error",
            "date_unreadable",
            "doc_date",
            f"The document date '{ctx.raw_date}' could not be interpreted as a valid date.",
        )

    if doc_date:
        if doc_date > ctx.today:
            _add(
                flags,
                "error",
                "date_future",
                "doc_date",
                f"The document date {doc_date.isoformat()} is in the future.",
            )

        if (ctx.today - doc_date).days > 365:
            _add(
                flags,
                "warning",
                "date_old",
                "doc_date",
                f"The document date {doc_date.isoformat()} is more than 365 days old.",
            )

        if doc_date < date(2017, 7, 1) and (vendor_gstin or buyer_gstin):
            _add(
                flags,
                "warning",
                "date_pre_gst",
                "doc_date",
                "The document date is before the introduction of GST on 1 July 2017, but a GSTIN is present.",
            )

    # ---------------------------------------------------------
    # 4. Amount validation
    # ---------------------------------------------------------
    subtotal = _decimal(fields.get("subtotal"))
    cgst = _decimal(fields.get("cgst"))
    sgst = _decimal(fields.get("sgst"))
    igst = _decimal(fields.get("igst"))
    round_off = _decimal(fields.get("round_off"))
    gst = _decimal(fields.get("gst"))
    total = _decimal(fields.get("total"))

    if total is not None and total <= ZERO:
        _add(
            flags,
            "error",
            "total_nonpositive",
            "total",
            f"The document total {_money(total)} must be greater than zero.",
        )

    if subtotal is not None and total is not None:
        tax_total = (
            gst
            if gst is not None and all(
                value is None or value == ZERO
                for value in (cgst, sgst, igst)
            )
            else (cgst or ZERO) + (sgst or ZERO) + (igst or ZERO)
        )

        calculated = subtotal + tax_total + (round_off or ZERO)

        difference = abs(calculated - total)

        if difference > ONE:
            _add(
                flags,
                "error",
                "totals_mismatch",
                "total",
                f"The calculated total {_money(calculated)} differs from the extracted total {_money(total)} by {_money(difference)}.",
            )

    if cgst is not None and sgst is not None:
        if abs(cgst - sgst) > HALF:
            _add(
                flags,
                "error",
                "cgst_sgst_unequal",
                "cgst",
               f"CGST {_money(cgst)} and SGST {_money(sgst)} differ by more than \u20b90.50.",
            )

    if (igst or ZERO) > ZERO and (
        (cgst or ZERO) > ZERO or (sgst or ZERO) > ZERO
    ):
        _add(
            flags,
            "error",
            "igst_and_cgst",
            "igst",
            "IGST and CGST/SGST have both been charged on the same document.",
        )

    # ---------------------------------------------------------
    # 5. Supply type validation
    # ---------------------------------------------------------
    vendor_state = _gstin_state(vendor_gstin)
    buyer_state = _gstin_state(buyer_gstin)

    place_state = _place_of_supply_code(fields.get("place_of_supply"))
    destination_state = place_state or buyer_state

    if vendor_state and destination_state:
        inter_state = vendor_state != destination_state

        if inter_state and (
            (cgst or ZERO) > ZERO or (sgst or ZERO) > ZERO
        ):
            _add(
                flags,
                "error",
                "supply_type",
                "place_of_supply",
                "This is an inter-state supply, but CGST/SGST has been charged instead of IGST.",
            )

        elif not inter_state and (igst or ZERO) > ZERO:
            _add(
                flags,
                "error",
                "supply_type",
                "igst",
                "This is an intra-state supply, but IGST has been charged instead of CGST/SGST.",
            )

    # ---------------------------------------------------------
    # 6. Tax rate validation
    # ---------------------------------------------------------
    total_tax = (cgst or ZERO) + (sgst or ZERO) + (igst or ZERO)

    if subtotal is not None and subtotal > ZERO:
        effective_rate = total_tax / subtotal * Decimal("100")

        normal_rate = any(
            abs(effective_rate - rate) <= Decimal("0.35")
            for rate in ALLOWED_TAX_RATES
        )

        if not normal_rate:
            _add(
                flags,
                "warning",
                "tax_rate_unusual",
                "total",
                f"The effective GST rate of {effective_rate:.2f}% is unusual.",
            )

        if doc_date and doc_date >= date(2025, 9, 22):
            retired_rate = any(
                abs(effective_rate - rate) <= Decimal("0.35")
                for rate in (Decimal("12"), Decimal("28"))
            )

            if retired_rate:
                _add(
                    flags,
                    "warning",
                    "tax_rate_retired",
                    "total",
                    f"The effective GST rate of {effective_rate:.2f}% is a 12% or 28% slab flagged for review after 22 September 2025.",
                )

    # ---------------------------------------------------------
    # 7. Document number format
    # ---------------------------------------------------------
    doc_no = fields.get("doc_no")

    if doc_no:
        doc_no = str(doc_no).strip()

        if len(doc_no) > 16 or not re.fullmatch(r"[A-Za-z0-9/-]+", doc_no):
            _add(
                flags,
                "warning",
                "docno_format",
                "doc_no",
                f"The document number '{doc_no}' has an unusual format.",
            )

    # ---------------------------------------------------------
    # 8. Duplicate checks
    # ---------------------------------------------------------
    if ctx.duplicate_of:
        _add(
            flags,
            "error",
            "duplicate_invoice",
            "doc_no",
            f"This invoice appears to duplicate an earlier document: {ctx.duplicate_of}.",
        )

    if ctx.same_file_as:
        _add(
            flags,
            "warning",
            "duplicate_file",
            None,
            f"This file has already been uploaded as '{ctx.same_file_as}'.",
        )

    # ---------------------------------------------------------
    # 9. OCR confidence
    # ---------------------------------------------------------
    if (
        ctx.read_method
        and "ocr" in ctx.read_method.lower()
        and ctx.ocr_confidence is not None
        and float(ctx.ocr_confidence) < 65
    ):
        _add(
            flags,
            "warning",
            "low_ocr_confidence",
            None,
            f"OCR confidence is {float(ctx.ocr_confidence):.2f}%, below the 65% threshold.",
        )

    # ---------------------------------------------------------
    # 10. AI and rules disagreement
    # ---------------------------------------------------------
    ai_total = _decimal(ctx.ai_total)
    rules_total = _decimal(ctx.rules_total)

    if ai_total is not None and rules_total is not None:
        difference = abs(ai_total - rules_total)

        if difference > ONE:
            _add(
                flags,
                "warning",
                "engines_disagree",
                "total",
                f"Claude total {_money(ai_total)} and rules total {_money(rules_total)} differ by {_money(difference)}.",
            )

    # ---------------------------------------------------------
    # 11. AI note
    # ---------------------------------------------------------
    if ctx.ai_note and ctx.ai_note.strip():
        _add(
            flags,
            "info",
            "ai_note",
            None,
            f"AI review note: {ctx.ai_note.strip()}",
        )

    return flags


def decide_status(flags: list[Flag]) -> str:
    """A document needs review if any validation error exists."""
    if any(flag.level == "error" for flag in flags):
        return "needs_review"

    return "valid"
