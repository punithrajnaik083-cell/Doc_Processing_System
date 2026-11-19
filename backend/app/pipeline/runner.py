"""Pipeline runner orchestrating reading, classification, extraction, and validation stages."""
import io
import time
import traceback
from datetime import datetime, timezone
from uuid import UUID
from typing import Optional

from PIL import Image
from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.models import Document, DocumentStatus, ProcessingEvent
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


def process_document(document_id: UUID) -> None:
    """
    Main processing entrypoint for a single document.
    Executes: read -> (classify -> extract -> validate stubs).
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
            except Exception as e:
                # Preview save failure shouldn't fail reading
                pass

        # Check if pages were skipped
        if read_res.page_count > read_res.pages_processed:
            _create_event(
                db,
                doc.id,
                "read",
                f"Only the first {read_res.pages_processed} of {read_res.page_count} pages were processed.",
            )

        # Update document read fields
        doc.raw_text = read_res.text
        doc.read_method = read_res.method
        doc.ocr_confidence = read_res.confidence
        doc.page_count = read_res.page_count
        if preview_path:
            doc.preview_path = preview_path

        # 3. Stage: CLASSIFY (stub for Prompt 4)
        current_stage = "classify"
        # 4. Stage: EXTRACT (stub for Prompt 4)
        current_stage = "extract"
        # 5. Stage: VALIDATE (stub for Prompt 4)
        current_stage = "validate"

        # Prompt 4 temporary status: when read succeeds, set status "needs_review"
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
