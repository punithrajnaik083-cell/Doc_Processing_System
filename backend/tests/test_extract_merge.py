"""Unit tests for extraction merge logic (AI + Rules fallback)."""
from decimal import Decimal
from unittest.mock import patch

from app.pipeline.extract_ai import AiExtraction, AiResult, AiUnavailable
from app.pipeline.extract_rules import RulesResult
from app.pipeline.runner import merge_extractions


def test_ai_wins_when_present():
    """Verify AI values take precedence over rules values."""
    rules_res = RulesResult(
        fields={
            "doc_no": "RULES-001",
            "vendor_name": "Rules Vendor Ltd",
            "total": Decimal("100.00"),
        },
        corrected_fields=[],
        raw_date=None,
    )

    fake_ai = AiResult(
        data=AiExtraction(
            document_type="Tax Invoice",
            invoice_number="AI-999",
            vendor_name="AI Vendor Ltd",
            total_amount=150.50,
            notes="",
        ),
        input_tokens=1000,
        output_tokens=200,
        model="claude-sonnet-5-5",
    )

    merged = merge_extractions(
        rules_res=rules_res,
        ai_result=fake_ai,
        classifier_doc_type="Tax Invoice",
        from_ocr=False,
    )

    assert merged["engine"] == "claude+rules"
    assert merged["fields"]["doc_no"] == "AI-999"
    assert merged["sources"]["doc_no"] == "ai"
    assert merged["fields"]["vendor_name"] == "AI Vendor Ltd"
    assert merged["sources"]["vendor_name"] == "ai"
    assert merged["fields"]["total"] == Decimal("150.50")
    assert merged["sources"]["total"] == "ai"


def test_rules_fill_gaps():
    """Verify rules fill in any gaps left missing by AI."""
    rules_res = RulesResult(
        fields={
            "doc_no": "RULES-002",
            "vendor_name": "Fallback Vendor",
            "total": Decimal("500.00"),
        },
        corrected_fields=[],
        raw_date=None,
    )

    fake_ai = AiResult(
        data=AiExtraction(
            document_type="Tax Invoice",
            invoice_number="AI-888",
            vendor_name=None,
            total_amount=None,
            notes="",
        ),
        input_tokens=500,
        output_tokens=100,
        model="claude-sonnet-5-5",
    )

    merged = merge_extractions(
        rules_res=rules_res,
        ai_result=fake_ai,
        classifier_doc_type="Tax Invoice",
        from_ocr=False,
    )

    assert merged["fields"]["doc_no"] == "AI-888"
    assert merged["sources"]["doc_no"] == "ai"
    assert merged["fields"]["vendor_name"] == "Fallback Vendor"
    assert merged["sources"]["vendor_name"] == "rules"
    assert merged["fields"]["total"] == Decimal("500.00")
    assert merged["sources"]["total"] == "rules"


def test_bad_ai_date_falls_back_to_rules():
    """Verify invalid AI date falls back to valid rules date."""
    rules_res = RulesResult(
        fields={"doc_date": "2026-10-15"},
        corrected_fields=[],
        raw_date=None,
    )

    fake_ai = AiResult(
        data=AiExtraction(
            document_type="Invoice",
            invoice_date="31/02/2026",  # invalid calendar date
            notes="",
        ),
        input_tokens=500,
        output_tokens=100,
        model="claude-sonnet-5-5",
    )

    merged = merge_extractions(
        rules_res=rules_res,
        ai_result=fake_ai,
        classifier_doc_type="Invoice",
        from_ocr=False,
    )

    assert merged["fields"]["doc_date"] == "2026-10-15"
    assert merged["sources"]["doc_date"] == "rules"


def test_floats_become_quantized_decimals():
    """Verify float numbers from AI are converted immediately to 2-decimal Decimals."""
    rules_res = RulesResult(fields={}, corrected_fields=[], raw_date=None)

    fake_ai = AiResult(
        data=AiExtraction(
            document_type="Receipt",
            total_amount=123.456,
            subtotal=100.0,
            notes="",
        ),
        input_tokens=500,
        output_tokens=100,
        model="claude-sonnet-5-5",
    )

    merged = merge_extractions(
        rules_res=rules_res,
        ai_result=fake_ai,
        classifier_doc_type="Receipt",
        from_ocr=False,
    )

    assert isinstance(merged["fields"]["total"], Decimal)
    assert merged["fields"]["total"] == Decimal("123.46")
    assert isinstance(merged["fields"]["subtotal"], Decimal)
    assert merged["fields"]["subtotal"] == Decimal("100.00")


def test_ai_unavailable_fallback():
    """Verify merge without AI cleanly uses rules engine."""
    rules_res = RulesResult(
        fields={
            "doc_no": "RULES-FALLBACK-101",
            "total": Decimal("999.00"),
        },
        corrected_fields=[],
        raw_date=None,
    )

    merged = merge_extractions(
        rules_res=rules_res,
        ai_result=None,
        classifier_doc_type="Tax Invoice",
        from_ocr=False,
    )

    assert merged["engine"] == "rules"
    assert merged["fields"]["doc_no"] == "RULES-FALLBACK-101"
    assert merged["sources"]["doc_no"] == "rules"
    assert merged["fields"]["total"] == Decimal("999.00")
    assert merged["sources"]["total"] == "rules"
