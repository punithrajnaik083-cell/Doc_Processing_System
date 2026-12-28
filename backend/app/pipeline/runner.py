"""Pipeline runner orchestrating reading, classification, extraction, and validation stages."""
import io
import json
import logging
import re
import time
import traceback
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Optional
from uuid import UUID

from PIL import Image
from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.models import Document, DocumentStatus, ExtractedField, ProcessingEvent, ValidationFlag
from app.pipeline import gstin
from app.pipeline.classify import classify
from app.pipeline.extract_ai import AiExtraction, AiResult, AiUnavailable, extract_with_ai
from app.pipeline.extract_rules import RulesResult, extract_rules, parse_date_string
from app.storage import upload
from app.pipeline.validate import ValidationContext, validate, decide_status
from app.pipeline.reader import (
    ReadError,
    ProcessingTimeoutError,
    PROCESSING_TIMEOUT_MESSAGE,
    _check_deadline,
    read_document,
)


logger = logging.getLogger("doc_agent.pipeline")


def _log_pipeline_stage(
    document_id: UUID,
    stage: str,
    duration_ms: Optional[int],
    result: str,
):
    logger.info(
        json.dumps(
            {
                "event": "pipeline_stage",
                "document_id": str(document_id),
                "stage": stage,
                "duration_ms": duration_ms,
                "result": result,
            }
        )
    )


FIELD_KEYS = [
    "doc_no",
    "doc_date",
    "vendor_name",
    "vendor_gstin",
    "buyer_name",
    "buyer_gstin",
    "place_of_supply",
    "subtotal",
    "cgst",
    "sgst",
     "gst",
    "igst",
    "round_off",
     "total",
    "currency",
    "tracking_number",
    "transporter",
]


AI_FIELD_MAP = {
    "doc_no": "invoice_number",
    "doc_date": "invoice_date",
    "vendor_name": "vendor_name",
    "vendor_gstin": "vendor_gstin",
    "buyer_name": "buyer_name",
    "buyer_gstin": "buyer_gstin",
    "place_of_supply": "place_of_supply",
    "subtotal": "subtotal",
    "cgst": "cgst",
    "gst": "gst",
    "sgst": "sgst",
    "igst": "igst",
    "round_off": "round_off",
    "total": "total_amount",
    "currency": "currency",
    "tracking_number": "tracking_number",
    "transporter": "transporter",
}

def _log_pipeline_stage(
    doc_id: UUID,
    stage: str,
    duration_ms: Optional[int],
    result: str,
):
    """Emit a structured pipeline-stage log without sensitive document content."""
    logger.info(
        json.dumps(
            {
                "event": "pipeline_stage",
                "document_id": str(doc_id),
                "stage": stage,
                "duration_ms": duration_ms,
                "result": result,
            }
        )
    )


def _create_event(db: Session, doc_id: UUID, stage: str, message: str, duration_ms: Optional[int] = None):
    """Record a processing event with timing."""
    event = ProcessingEvent(
        document_id=doc_id,
        stage=stage,
        message=message,
        duration_ms=duration_ms,
    )
    db.add(event)
    db.commit()


def _save_preview_image(image: Image.Image, user_id: UUID, doc_id: UUID) -> str:
    """Resize image to max width 1200 px and upload preview JPEG to storage."""
    w, h = image.size
    preview_img = image
    if w > 1200:
        new_h = int(h * (1200 / w))
        preview_img = image.resize((1200, new_h), Image.Resampling.LANCZOS)

    if preview_img.mode != "RGB":
        preview_img = preview_img.convert("RGB")

    buf = io.BytesIO()
    preview_img.save(buf, format="JPEG", quality=85)
    preview_bytes = buf.getvalue()

    preview_path = f"{user_id}/{doc_id}/preview.jpg"
    upload(preview_path, preview_bytes, "image/jpeg")
    return preview_path


def compute_financial_year(doc_date_val: Optional[date | str]) -> Optional[str]:
    """Compute financial year in 'YYYY-YY' format (April to March)."""
    if not doc_date_val:
        return None
    try:
        if isinstance(doc_date_val, str):
            dt = datetime.strptime(doc_date_val, "%Y-%m-%d").date()
        else:
            dt = doc_date_val

        if dt.month >= 4:
            return f"{dt.year}-{str(dt.year + 1)[-2:]}"
        return f"{dt.year - 1}-{str(dt.year)[-2:]}"
    except Exception:
        return None


def merge_extractions(
    rules_res: RulesResult,
    ai_result: Optional[AiResult],
    classifier_doc_type: str,
    from_ocr: bool,
) -> dict[str, Any]:
    """
    Merge rules extraction and AI extraction following Prompt 6 rules:
    - AI value wins if present, else rules value, else null.
    - AI GSTINs: uppercase, strip non-alphanumerics, OCR repair if checksum fails.
    - AI amounts: Decimal(str(v)).quantize(Decimal("0.01")).
    - AI date: parse with parse_date_string; if invalid date, use rules date.
    - Document type: AI type if not Unknown, else classifier type.
    """
    rf = rules_res.fields or {}
    ai_data: Optional[AiExtraction] = ai_result.data if ai_result else None

    # Document type resolution
    # Document type resolution
# Prefer the rule-based classifier; use AI only as a fallback.
    if classifier_doc_type and classifier_doc_type != "Unknown":
        final_doc_type = classifier_doc_type
    elif ai_data and ai_data.document_type != "Unknown":
        final_doc_type = ai_data.document_type
    else:
        final_doc_type = "Unknown"

    merged_fields: dict[str, Any] = {}
    sources: dict[str, str] = {}
    corrected_fields: list[str] = list(rules_res.corrected_fields or [])

    ai_total_dec: Optional[Decimal] = None

    for field in FIELD_KEYS:
        ai_attr = AI_FIELD_MAP[field]
        ai_val = getattr(ai_data, ai_attr, None) if ai_data else None
        rules_val = rf.get(field)

        final_val = None
        src = None

        if ai_val is not None:
            # 1. GSTIN fields
            if field in ("vendor_gstin", "buyer_gstin"):
                clean_gstin = re.sub(r"[^0-9A-Z]", "", str(ai_val).upper())
                if from_ocr:
                    chk = gstin.check_gstin(clean_gstin)
                    if not chk.checksum_ok:
                        repaired, was_changed = gstin.repair_ocr(clean_gstin)
                        if was_changed:
                            clean_gstin = repaired
                            corrected_fields.append(field)
                final_val = clean_gstin if clean_gstin else None
                src = "ai" if final_val is not None else None

            # 2. Amounts
            elif field in ("subtotal", "cgst", "sgst", "igst", "gst", "round_off", "total"):
                try:
                    final_val = Decimal(str(ai_val)).quantize(Decimal("0.01"))
                    src = "ai"
                    if field == "total":
                        ai_total_dec = final_val
                except Exception:
                    final_val = rules_val
                    src = "rules" if rules_val is not None else None

            # 3. Date
            elif field == "doc_date":
                iso_d, _ = parse_date_string(str(ai_val))
                if iso_d:
                    final_val = iso_d
                    src = "ai"
                else:
                    # Invalid AI date falls back to rules date
                    final_val = rules_val
                    src = "rules" if rules_val is not None else None

            # 4. Other fields
            else:
                str_val = str(ai_val).strip() if isinstance(ai_val, str) else ai_val
                final_val = str_val if str_val else None
                src = "ai" if final_val is not None else None

        # Fallback to rules value
        if final_val is None and rules_val is not None:
            final_val = rules_val
            src = "rules"

        merged_fields[field] = final_val
        if src and final_val is not None:
            sources[field] = src

    # Notes
    ai_note_raw = ai_data.notes.strip() if (ai_data and ai_data.notes) else ""
    ai_note = ai_note_raw if ai_note_raw else None

    # AI raw JSON
    ai_raw = ai_data.model_dump() if ai_data else None

    bank_statement = None

    if ai_data and final_doc_type == "Bank Statement":
        bank_statement = {
            "account_holder": ai_data.account_holder,
            "account_number": ai_data.account_number,
            "statement_period_start": ai_data.statement_period_start,
            "statement_period_end": ai_data.statement_period_end,
            "opening_balance": ai_data.opening_balance,
            "closing_balance": ai_data.closing_balance,
            "transactions": [
                transaction.model_dump()
                for transaction in (ai_data.transactions or [])
                if not (
                    transaction.debit is None
                    and transaction.credit is None
                    and (transaction.description or "").strip().upper()
                    in {"OPENING BALANCE", "CLOSING BALANCE"}
                )
            ],
        }

    # Rules raw JSON
    rules_raw: dict[str, Any] = {}
    for k, v in rf.items():
        if isinstance(v, Decimal):
            rules_raw[k] = str(v)
        elif isinstance(v, (date, datetime)):
            rules_raw[k] = v.isoformat()
        else:
            rules_raw[k] = v

    engine = "gemini+rules" if ai_result else "rules"

    return {
        "doc_type": final_doc_type,
        "fields": merged_fields,
        "bank_statement": bank_statement,
        "sources": sources,
        "ai_raw": ai_raw,
        "rules_raw": rules_raw,
        "ai_note": ai_note,
        "engine": engine,
        "ai_model": ai_result.model if ai_result else None,
        "ai_input_tokens": ai_result.input_tokens if ai_result else 0,
        "ai_output_tokens": ai_result.output_tokens if ai_result else 0,
        "ai_total": ai_total_dec,
        "rules_total": rf.get("total"),
        "corrected_fields": corrected_fields,
    }


def process_document(document_id: UUID) -> None:
    """
    Main processing entrypoint for a single document.
    Executes: read -> classify -> extract (rules + Claude AI) -> (validate stub).
    """
    start_total_time = time.perf_counter()
    deadline = time.monotonic() + 300
    current_stage = "system"

    if SessionLocal is None:
        raise RuntimeError("Database is not configured.")

    db: Session = SessionLocal()
    try:
        doc = db.query(Document).filter(Document.id == document_id).first()
        if not doc:
            return

        if not doc.storage_path:
            doc.status = DocumentStatus.FAILED.value
            doc.failure_stage = "read"
            doc.failure_reason = "Original document storage path is missing."
            db.commit()
            return

        # 1. Download original file from storage
        current_stage = "read"
        from app.storage import download
        _check_deadline(deadline)
        data = download(doc.storage_path)
        _check_deadline(deadline)

        # 2. Stage: READ
        t0 = time.perf_counter()
        read_res = read_document(
            data,
            doc.ext,
            settings.MAX_PAGES,
            deadline=deadline,
        )
        _check_deadline(deadline)
        read_duration_ms = int((time.perf_counter() - t0) * 1000)

        # Format read event message
        char_count = len(read_res.text)
        if read_res.method == "pdf_text":
            read_msg = f"PDF text layer: {char_count:,} characters"
        else:
            conf_str = f", {read_res.confidence:.0f}% confidence" if read_res.confidence is not None else ""
            read_msg = f"OCR: {char_count:,} characters{conf_str}"

        _create_event(db, doc.id, "read", read_msg, read_duration_ms)
        _log_pipeline_stage(
            doc.id,
            "read",
            read_duration_ms,
            f"{read_res.method}; pages={read_res.pages_processed}/{read_res.page_count}",
        )

        # Save preview image if generated
        _check_deadline(deadline)
        preview_path = None
        if read_res.page_images:
            try:
                preview_path = _save_preview_image(read_res.page_images[0], doc.user_id, doc.id)
            except Exception:
                pass

        if read_res.page_count > read_res.pages_processed:
            _create_event(
                db,
                doc.id,
                "read",
                f"Only the first {read_res.pages_processed} of {read_res.page_count} pages were processed.",
            )

        doc.raw_text = read_res.text
        doc.read_method = read_res.method
        doc.ocr_confidence = read_res.confidence
        doc.page_count = read_res.page_count
        if preview_path:
            doc.preview_path = preview_path
        db.commit()

        # 3. Stage: CLASSIFY
        current_stage = "classify"
        _check_deadline(deadline)
        t0 = time.perf_counter()
        classify_res = classify(read_res.text)
        _check_deadline(deadline)
        classify_duration_ms = int((time.perf_counter() - t0) * 1000)

        matched_signals_str = f"found: {', '.join(classify_res.matched)}" if classify_res.matched else "no signals"
        _create_event(db, doc.id, "classify", f"{classify_res.doc_type} ({matched_signals_str})", classify_duration_ms)
        _log_pipeline_stage(
            doc.id,
            "classify",
            classify_duration_ms,
            f"type={classify_res.doc_type}",
        )

        # 4. Stage: EXTRACT
        current_stage = "extract"
        t0 = time.perf_counter()
        from_ocr = read_res.method in ("ocr", "ocr_scanned_pdf")

        # Run rules first
        _check_deadline(deadline)
        rules_res = extract_rules(read_res.text, from_ocr=from_ocr)
        _check_deadline(deadline)

        # Run AI extraction if enabled
        ai_res: Optional[AiResult] = None
        ai_error: Optional[str] = None

        if settings.AI_ENABLED:
            try:
                ai_res = extract_with_ai(
                    text=read_res.text,
                    images=read_res.page_images,
                    rules_type_guess=classify_res.doc_type,
                    deadline=deadline,
                )
            except ProcessingTimeoutError:
                raise
            except AiUnavailable as e:
                ai_error = str(e)
            except Exception as e:
                ai_error = type(e).__name__

            if ai_error:
                _create_event(
                    db,
                    doc.id,
                    "extract",
                    f"Gemini unavailable ({ai_error}); used the rules engine",
                )

        extract_duration_ms = int((time.perf_counter() - t0) * 1000)
        _check_deadline(deadline)

        merged = merge_extractions(
            rules_res=rules_res,
            ai_result=ai_res,
            classifier_doc_type=classify_res.doc_type,
            from_ocr=from_ocr,
        )
        _log_pipeline_stage(
            doc.id,
            "extract",
            extract_duration_ms,
            f"engine={merged['engine']}; fields={len(merged['sources'])}",
        )

        final_doc_type = merged["doc_type"]
        doc.doc_type = final_doc_type

        # Check if both classifier and AI say Unknown
        if final_doc_type == "Unknown":
            doc.status = DocumentStatus.FAILED.value
            doc.failure_stage = "classify"
            doc.failure_reason = "This doesn't look like an invoice, receipt or other business document."
            doc.processing_ms = int((time.perf_counter() - start_total_time) * 1000)
            doc.processed_at = datetime.now(timezone.utc)
            # Save partial extraction for Unknown documents
            mf = merged["fields"]
            sources = merged["sources"]

            existing_ef = db.query(ExtractedField).filter(
                ExtractedField.document_id == doc.id
            ).first()

            if not existing_ef:
                ef = ExtractedField(
                    document_id=doc.id,
                    vendor_name=mf.get("vendor_name"),
                    currency=mf.get("currency") or "INR",
                    sources=sources or {},
                    ai_raw=merged.get("ai_raw"),
                    rules_raw=merged.get("rules_raw"),
                )
                db.add(ef)
            else:
                existing_ef.vendor_name = mf.get("vendor_name")
                existing_ef.sources = sources or {}
                existing_ef.ai_raw = merged.get("ai_raw")
                existing_ef.rules_raw = merged.get("rules_raw")
            db.commit()
            _create_event(
                db,
                doc.id,
                "classify",
                "Failed: This doesn't look like an invoice, receipt or other business document.",
            )
            return

        mf = merged["fields"]
        sources = merged["sources"]

        doc_date_parsed = None
        if mf.get("doc_date"):
            try:
                doc_date_parsed = datetime.strptime(mf["doc_date"], "%Y-%m-%d").date()
            except Exception:
                doc_date_parsed = None

        fy = compute_financial_year(doc_date_parsed)

        # Save or update extracted_fields
        existing_ef = db.query(ExtractedField).filter(ExtractedField.document_id == doc.id).first()
        if not existing_ef:
            ef = ExtractedField(
                document_id=doc.id,
                doc_no=mf.get("doc_no"),
                doc_date=doc_date_parsed,
                vendor_name=mf.get("vendor_name"),
                vendor_gstin=mf.get("vendor_gstin"),
                buyer_name=mf.get("buyer_name"),
                buyer_gstin=mf.get("buyer_gstin"),
                place_of_supply=mf.get("place_of_supply"),
                subtotal=mf.get("subtotal"),
                cgst=mf.get("cgst"),
                sgst=mf.get("sgst"),
                igst=mf.get("igst"),
                round_off=mf.get("round_off"),
                total=mf.get("total"),
                currency=mf.get("currency") or "INR",
                tracking_number=mf.get("tracking_number"),
                transporter=mf.get("transporter"),
                financial_year=fy,
                sources=sources,
                ai_raw=merged["ai_raw"],
                rules_raw=merged["rules_raw"],
                ai_note=merged["ai_note"],
            )
            db.add(ef)
        else:
            existing_ef.doc_no = mf.get("doc_no")
            existing_ef.doc_date = doc_date_parsed
            existing_ef.vendor_name = mf.get("vendor_name")
            existing_ef.vendor_gstin = mf.get("vendor_gstin")
            existing_ef.buyer_name = mf.get("buyer_name")
            existing_ef.buyer_gstin = mf.get("buyer_gstin")
            existing_ef.place_of_supply = mf.get("place_of_supply")
            existing_ef.subtotal = mf.get("subtotal")
            existing_ef.cgst = mf.get("cgst")
            existing_ef.sgst = mf.get("sgst")
            existing_ef.igst = mf.get("igst")
            existing_ef.round_off = mf.get("round_off")
            existing_ef.total = mf.get("total")
            existing_ef.currency = mf.get("currency") or "INR"
            existing_ef.tracking_number = mf.get("tracking_number")
            existing_ef.transporter = mf.get("transporter")
            existing_ef.financial_year = fy
            existing_ef.sources = sources
            existing_ef.ai_raw = merged["ai_raw"]
            existing_ef.rules_raw = merged["rules_raw"]
            existing_ef.ai_note = merged["ai_note"]

        doc.engine = merged["engine"]
        doc.ai_model = merged["ai_model"]
        doc.ai_input_tokens = merged["ai_input_tokens"]
        doc.ai_output_tokens = merged["ai_output_tokens"]

        fields_found_count = len(sources)
        total_tokens = merged["ai_input_tokens"] + merged["ai_output_tokens"]

        if merged["engine"] == "gemini+rules":
            _create_event(
                db,
                doc.id,
                "extract",
                f"Claude + rules: {fields_found_count} of 14 fields found, {total_tokens:,} tokens",
                extract_duration_ms,
            )
        else:
            _create_event(
                db,
                doc.id,
                "extract",
                f"Rules: {fields_found_count} of 14 fields found",
                extract_duration_ms,
            )

        # 5. Stage: VALIDATE (stub for Prompt 6)
              # 5. Stage: VALIDATE
        current_stage = "validate"
        _check_deadline(deadline)

        # Helper: normalize invoice numbers for duplicate comparison.
        def normalize_doc_no(value):
            return re.sub(r"\s+", "", str(value or "")).upper()

        # Find possible duplicate invoices belonging to this user.
        duplicate_of = None

        if mf.get("doc_no") and fy:
            candidates = (
                db.query(Document, ExtractedField)
                .join(ExtractedField, ExtractedField.document_id == Document.id)
                .filter(
                    Document.user_id == doc.user_id,
                    Document.id != doc.id,
                    Document.status != DocumentStatus.FAILED.value,
                    ExtractedField.financial_year == fy,
                )
                .order_by(Document.created_at.asc())
                .all()
            )

            current_doc_no = normalize_doc_no(mf.get("doc_no"))
            current_gstin = str(mf.get("vendor_gstin") or "").strip().upper()
            current_vendor = str(mf.get("vendor_name") or "").strip().casefold()

            for old_doc, old_fields in candidates:
                old_doc_no = normalize_doc_no(old_fields.doc_no)

                if not old_doc_no or old_doc_no != current_doc_no:
                    continue

                old_gstin = str(old_fields.vendor_gstin or "").strip().upper()
                old_vendor = str(old_fields.vendor_name or "").strip().casefold()

                if current_gstin and old_gstin:
                    same_vendor = current_gstin == old_gstin
                else:
                    same_vendor = bool(current_vendor and old_vendor and current_vendor == old_vendor)

                if same_vendor:
                    duplicate_of = old_doc.filename
                    break

        # Find an earlier upload with the same SHA-256 fingerprint.
        same_file_as = None

        previous_file = (
            db.query(Document)
            .filter(
                Document.user_id == doc.user_id,
                Document.id != doc.id,
                Document.sha256 == doc.sha256,
            )
            .order_by(Document.created_at.asc())
            .first()
        )

        if previous_file:
            same_file_as = previous_file.filename

        # Build validation context from the document and extraction results.
        validation_context = ValidationContext(
            doc_type=doc.doc_type or "Unknown",
            read_method=doc.read_method,
            ocr_confidence=doc.ocr_confidence,
            corrected_fields=merged.get("corrected_fields") or [],
            ai_total=merged.get("ai_total"),
            rules_total=merged.get("rules_total"),
            ai_note=merged.get("ai_note"),
            bank_statement=merged.get("bank_statement"),
            duplicate_of=duplicate_of,
            same_file_as=same_file_as,
            raw_date=getattr(rules_res, "raw_date", None),
        )

        # Run all validation rules.
        validate_start = time.perf_counter()
        print("DEBUG AMOUNTS:", {k: mf.get(k) for k in ("subtotal", "cgst", "sgst", "igst", "gst", "round_off", "total")})
        flags = validate(mf, validation_context)
        validate_duration_ms = int(
            (time.perf_counter() - validate_start) * 1000
        )

        # Remove previous flags so reprocessing does not create duplicates.
        db.query(ValidationFlag).filter(
            ValidationFlag.document_id == doc.id
        ).delete(synchronize_session=False)

        # Save the new validation flags.
        for flag in flags:
            db.add(
                ValidationFlag(
                    document_id=doc.id,
                    level=flag.level,
                    code=flag.code,
                    field=flag.field,
                    message=flag.message,
                )
            )

        # Decide the final document status.
        doc.status = decide_status(flags)

        total_duration_ms = int(
            (time.perf_counter() - start_total_time) * 1000
        )
        doc.processing_ms = total_duration_ms
        doc.processed_at = datetime.now(timezone.utc)

        # Save partial extraction for Unknown documents
        mf = merged["fields"]
        sources = merged["sources"]

        existing_ef = db.query(ExtractedField).filter(
            ExtractedField.document_id == doc.id
        ).first()

        if not existing_ef:
            ef = ExtractedField(
                document_id=doc.id,
                vendor_name=mf.get("vendor_name"),
                currency=mf.get("currency") or "INR",
                sources=sources or {},
                ai_raw=merged.get("ai_raw"),
                rules_raw=merged.get("rules_raw"),
            )
            db.add(ef)
        else:
            existing_ef.vendor_name = mf.get("vendor_name")
            existing_ef.sources = sources or {}
            existing_ef.ai_raw = merged.get("ai_raw")
            existing_ef.rules_raw = merged.get("rules_raw")





        # Commit status and validation flags.
        _check_deadline(deadline)
        db.commit()

        # Record validation summary in processing events.
        error_count = sum(1 for flag in flags if flag.level == "error")
        warning_count = sum(1 for flag in flags if flag.level == "warning")
        info_count = sum(1 for flag in flags if flag.level == "info")
        _log_pipeline_stage(
            doc.id,
            "validate",
            validate_duration_ms,
            f"errors={error_count}; warnings={warning_count}; info={info_count}; status={doc.status}",
        )

        _create_event(
            db,
            doc.id,
            "validate",
            f"{error_count} errors, {warning_count} warnings, {info_count} checks",
            validate_duration_ms,
        )

    except ProcessingTimeoutError:
        db.rollback()
        doc = db.query(Document).filter(Document.id == document_id).first()
        if doc:
            doc.status = DocumentStatus.FAILED.value
            doc.failure_stage = "system"
            doc.failure_reason = PROCESSING_TIMEOUT_MESSAGE
            doc.processing_ms = int((time.perf_counter() - start_total_time) * 1000)
            doc.processed_at = datetime.now(timezone.utc)
            db.commit()
            _create_event(
                db,
                doc.id,
                "system",
                f"Failed: {PROCESSING_TIMEOUT_MESSAGE}",
            )

    except ReadError as e:
        db.rollback()
        doc = db.query(Document).filter(Document.id == document_id).first()
        if doc:
            doc.status = DocumentStatus.FAILED.value
            doc.failure_stage = "read"
            doc.failure_reason = str(e)
            doc.processing_ms = int((time.perf_counter() - start_total_time) * 1000)
            doc.processed_at = datetime.now(timezone.utc)
            db.commit()
            _create_event(db, doc.id, "read", f"Failed: {str(e)}")

    except Exception as e:
        db.rollback()
        traceback.print_exc()
        doc = db.query(Document).filter(Document.id == document_id).first()
        if doc:
            doc.status = DocumentStatus.FAILED.value
            doc.failure_stage = current_stage
            doc.failure_reason = f"Something went wrong while processing ({current_stage}). Try 'Process again'."
            doc.processing_ms = int((time.perf_counter() - start_total_time) * 1000)
            doc.processed_at = datetime.now(timezone.utc)
            db.commit()
            _create_event(db, doc.id, current_stage, f"Error: {str(e)}")

    finally:
        db.close()
