"""Pipeline runner orchestrating reading, classification, extraction, and validation stages."""
import io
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
from app.models import Document, DocumentStatus, ExtractedField, ProcessingEvent
from app.pipeline.classify import classify
from app.pipeline.extract_rules import extract_rules
from app.pipeline.reader import ReadError, read_document
from app.storage import upload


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


def process_document(document_id: UUID) -> None:
    """
    Main processing entrypoint for a single document.
    Executes: read -> classify -> extract -> (validate stub).
    """
    start_total_time = time.perf_counter()
    current_stage = "read"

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
        from app.storage import download
        data = download(doc.storage_path)

        # 2. Stage: READ
        t0 = time.perf_counter()
        read_res = read_document(data, doc.ext, settings.MAX_PAGES)
        read_duration_ms = int((time.perf_counter() - t0) * 1000)

        # Format read event message
        char_count = len(read_res.text)
        if read_res.method == "pdf_text":
            read_msg = f"PDF text layer: {char_count:,} characters"
        else:
            conf_str = f", {read_res.confidence:.0f}% confidence" if read_res.confidence is not None else ""
            read_msg = f"OCR: {char_count:,} characters{conf_str}"

        _create_event(db, doc.id, "read", read_msg, read_duration_ms)

        # Save preview image if generated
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
        t0 = time.perf_counter()
        classify_res = classify(read_res.text)
        classify_duration_ms = int((time.perf_counter() - t0) * 1000)

        doc.doc_type = classify_res.doc_type

        if classify_res.doc_type == "Unknown":
            doc.status = DocumentStatus.FAILED.value
            doc.failure_stage = "classify"
            doc.failure_reason = "This doesn't look like an invoice, receipt or other business document."
            doc.processing_ms = int((time.perf_counter() - start_total_time) * 1000)
            doc.processed_at = datetime.now(timezone.utc)
            db.commit()
            _create_event(db, doc.id, "classify", "Failed: This doesn't look like an invoice, receipt or other business document.", classify_duration_ms)
            return

        matched_str = f" (found: {', '.join(classify_res.matched)})" if classify_res.matched else ""
        _create_event(db, doc.id, "classify", f"{classify_res.doc_type}{matched_str}", classify_duration_ms)

        # 4. Stage: EXTRACT
        current_stage = "extract"
        t0 = time.perf_counter()
        from_ocr = read_res.method in ("ocr", "ocr_scanned_pdf")
        rules_res = extract_rules(read_res.text, from_ocr=from_ocr)
        extract_duration_ms = int((time.perf_counter() - t0) * 1000)

        rf = rules_res.fields
        # Prepare sources map for non-empty fields
        sources: dict[str, str] = {}
        for k, v in rf.items():
            if v is not None:
                sources[k] = "rules"

        # Serialize rules_raw
        rules_raw: dict[str, Any] = {}
        for k, v in rf.items():
            if isinstance(v, Decimal):
                rules_raw[k] = str(v)
            elif isinstance(v, (date, datetime)):
                rules_raw[k] = v.isoformat()
            else:
                rules_raw[k] = v

        doc_date_parsed = None
        if rf.get("doc_date"):
            try:
                doc_date_parsed = datetime.strptime(rf["doc_date"], "%Y-%m-%d").date()
            except Exception:
                doc_date_parsed = None

        fy = compute_financial_year(doc_date_parsed)

        # Save or update extracted_fields
        existing_ef = db.query(ExtractedField).filter(ExtractedField.document_id == doc.id).first()
        if not existing_ef:
            ef = ExtractedField(
                document_id=doc.id,
                doc_no=rf.get("doc_no"),
                doc_date=doc_date_parsed,
                vendor_name=rf.get("vendor_name"),
                vendor_gstin=rf.get("vendor_gstin"),
                buyer_name=rf.get("buyer_name"),
                buyer_gstin=rf.get("buyer_gstin"),
                place_of_supply=rf.get("place_of_supply"),
                subtotal=rf.get("subtotal"),
                cgst=rf.get("cgst"),
                sgst=rf.get("sgst"),
                igst=rf.get("igst"),
                round_off=rf.get("round_off"),
                total=rf.get("total"),
                currency=rf.get("currency") or "INR",
                financial_year=fy,
                sources=sources,
                rules_raw=rules_raw,
            )
            db.add(ef)
        else:
            existing_ef.doc_no = rf.get("doc_no")
            existing_ef.doc_date = doc_date_parsed
            existing_ef.vendor_name = rf.get("vendor_name")
            existing_ef.vendor_gstin = rf.get("vendor_gstin")
            existing_ef.buyer_name = rf.get("buyer_name")
            existing_ef.buyer_gstin = rf.get("buyer_gstin")
            existing_ef.place_of_supply = rf.get("place_of_supply")
            existing_ef.subtotal = rf.get("subtotal")
            existing_ef.cgst = rf.get("cgst")
            existing_ef.sgst = rf.get("sgst")
            existing_ef.igst = rf.get("igst")
            existing_ef.round_off = rf.get("round_off")
            existing_ef.total = rf.get("total")
            existing_ef.currency = rf.get("currency") or "INR"
            existing_ef.financial_year = fy
            existing_ef.sources = sources
            existing_ef.rules_raw = rules_raw

        doc.engine = "rules"

        fields_found_count = len(sources)
        _create_event(db, doc.id, "extract", f"Rules: {fields_found_count} of 14 fields found", extract_duration_ms)

        # 5. Stage: VALIDATE (stub for Prompt 5)
        current_stage = "validate"
        doc.status = DocumentStatus.NEEDS_REVIEW.value
        total_duration_ms = int((time.perf_counter() - start_total_time) * 1000)
        doc.processing_ms = total_duration_ms
        doc.processed_at = datetime.now(timezone.utc)
        db.commit()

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
