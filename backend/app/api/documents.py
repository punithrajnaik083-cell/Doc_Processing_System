"""Document upload, listing, and detail API endpoints."""
import hashlib
import uuid
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.db import get_db
from app.models import (
    Batch,
    Document,
    DocumentStatus,
    ExtractedField,
    FlagLevel,
    ProcessingEvent,
    ValidationFlag,
)
from app.pipeline.intake import check_file
from app.schemas import (
    DocumentDetail,
    DocumentListResponse,
    DocumentSummary,
    ExtractedFieldsSchema,
    ProcessingEventSchema,
    ValidationFlagSchema,
)
from app.storage import signed_url, upload

router = APIRouter(prefix="/api/documents", tags=["documents"])


def _to_document_summary(doc: Document) -> DocumentSummary:
    """Helper to convert a Document model to DocumentSummary."""
    fields = doc.extracted_fields
    flags = doc.validation_flags or []

    error_count = sum(1 for f in flags if f.level == FlagLevel.ERROR or f.level == "error")
    warning_count = sum(1 for f in flags if f.level == FlagLevel.WARNING or f.level == "warning")

    return DocumentSummary(
        id=doc.id,
        filename=doc.filename,
        status=str(doc.status.value if hasattr(doc.status, "value") else doc.status),
        doc_type=doc.doc_type,
        vendor_name=fields.vendor_name if fields else None,
        doc_no=fields.doc_no if fields else None,
        doc_date=fields.doc_date.isoformat() if (fields and fields.doc_date) else None,
        total=str(fields.total) if (fields and fields.total is not None) else None,
        error_count=error_count,
        warning_count=warning_count,
        created_at=doc.created_at,
        failure_reason=doc.failure_reason,
    )


@router.post("", response_model=list[DocumentSummary], status_code=status.HTTP_201_CREATED)
async def upload_documents(
    files: list[UploadFile] = File(...),
    batch_name: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    """
    Accepts 1 to 50 files for upload.
    Runs intake validation, creates document records, and stores valid files in storage.
    """
    if len(files) > 50:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot upload more than 50 files at once."
        )

    user_id = UUID(settings.DEV_USER_ID)
    batch_id: Optional[UUID] = None

    if batch_name and batch_name.strip():
        new_batch = Batch(user_id=user_id, name=batch_name.strip())
        db.add(new_batch)
        db.flush()
        batch_id = new_batch.id

    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    results: list[DocumentSummary] = []

    for file in files:
        content = await file.read()
        sha256 = hashlib.sha256(content).hexdigest()
        filename = file.filename or "unknown"

        intake_res = check_file(filename, content, max_bytes)
        doc_id = uuid.uuid4()
        size_bytes = len(content)
        ext = intake_res.ext

        if intake_res.ok:
            storage_path = f"{user_id}/{doc_id}/original.{ext}"
            content_type = intake_res.mime_type or file.content_type or "application/octet-stream"

            # Upload to Supabase Storage
            try:
                upload(storage_path, content, content_type)
            except Exception as e:
                # If storage fails, mark as failed
                doc = Document(
                    id=doc_id,
                    user_id=user_id,
                    batch_id=batch_id,
                    filename=filename,
                    ext=ext,
                    mime_type=content_type,
                    size_bytes=size_bytes,
                    sha256=sha256,
                    storage_path=None,
                    status=DocumentStatus.FAILED.value,
                    failure_stage="storage",
                    failure_reason=f"Storage upload failed: {str(e)}",
                )
                db.add(doc)
                event = ProcessingEvent(
                    document_id=doc_id,
                    stage="storage",
                    message=f"Storage upload error: {str(e)}",
                )
                db.add(event)
                db.commit()
                results.append(_to_document_summary(doc))
                continue

            doc = Document(
                id=doc_id,
                user_id=user_id,
                batch_id=batch_id,
                filename=filename,
                ext=ext,
                mime_type=content_type,
                size_bytes=size_bytes,
                sha256=sha256,
                storage_path=storage_path,
                status=DocumentStatus.QUEUED.value,
            )
            db.add(doc)

            size_mb = size_bytes / (1024 * 1024)
            event_msg = f"Accepted {ext.upper()}, {size_mb:.1f} MB"
            event = ProcessingEvent(
                document_id=doc_id,
                stage="intake",
                message=event_msg,
            )
            db.add(event)
        else:
            doc = Document(
                id=doc_id,
                user_id=user_id,
                batch_id=batch_id,
                filename=filename,
                ext=ext,
                mime_type=file.content_type or "application/octet-stream",
                size_bytes=size_bytes,
                sha256=sha256,
                storage_path=None,
                status=DocumentStatus.FAILED.value,
                failure_stage="intake",
                failure_reason=intake_res.reason,
            )
            db.add(doc)

            event = ProcessingEvent(
                document_id=doc_id,
                stage="intake",
                message=intake_res.reason or "Intake failed",
            )
            db.add(event)

        db.commit()
        db.refresh(doc)
        results.append(_to_document_summary(doc))

    return results


@router.get("", response_model=DocumentListResponse)
def list_documents(
    status: Optional[str] = Query(None),
    batch_id: Optional[UUID] = Query(None),
    q: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """
    List documents filtered by status, batch_id, or search query q.
    Returns newest first with pagination and total count.
    """
    user_id = UUID(settings.DEV_USER_ID)

    query = (
        db.query(Document)
        .outerjoin(ExtractedField, Document.id == ExtractedField.document_id)
        .options(
            joinedload(Document.extracted_fields),
            joinedload(Document.validation_flags),
        )
        .filter(Document.user_id == user_id)
    )

    if status:
        query = query.filter(Document.status == status)

    if batch_id:
        query = query.filter(Document.batch_id == batch_id)

    if q and q.strip():
        search_term = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Document.filename.ilike(search_term),
                ExtractedField.vendor_name.ilike(search_term),
                ExtractedField.doc_no.ilike(search_term),
            )
        )

    total = query.with_entities(func.count(func.distinct(Document.id))).scalar() or 0

    documents = (
        query.order_by(Document.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    items = [_to_document_summary(d) for d in documents]
    return DocumentListResponse(items=items, total=total)


@router.get("/{id}", response_model=DocumentDetail)
def get_document_detail(
    id: UUID,
    db: Session = Depends(get_db),
):
    """
    Retrieve full document details, extracted fields, validation flags, and pipeline events.
    Returns signed preview URL if preview_path is set.
    """
    user_id = UUID(settings.DEV_USER_ID)

    doc = (
        db.query(Document)
        .options(
            joinedload(Document.extracted_fields),
            joinedload(Document.validation_flags),
            joinedload(Document.processing_events),
        )
        .filter(Document.id == id, Document.user_id == user_id)
        .first()
    )

    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found."
        )

    # Format fields
    fields_schema = None
    if doc.extracted_fields:
        ef = doc.extracted_fields
        fields_schema = ExtractedFieldsSchema(
            doc_no=ef.doc_no,
            doc_date=ef.doc_date.isoformat() if ef.doc_date else None,
            vendor_name=ef.vendor_name,
            vendor_gstin=ef.vendor_gstin,
            buyer_name=ef.buyer_name,
            buyer_gstin=ef.buyer_gstin,
            place_of_supply=ef.place_of_supply,
            subtotal=str(ef.subtotal) if ef.subtotal is not None else None,
            cgst=str(ef.cgst) if ef.cgst is not None else None,
            sgst=str(ef.sgst) if ef.sgst is not None else None,
            igst=str(ef.igst) if ef.igst is not None else None,
            round_off=str(ef.round_off) if ef.round_off is not None else None,
            total=str(ef.total) if ef.total is not None else None,
            currency=ef.currency or "INR",
            financial_year=ef.financial_year,
            sources=ef.sources or {},
            ai_note=ef.ai_note,
        )

    # Flags
    flags_schema = [
        ValidationFlagSchema(
            id=f.id,
            level=str(f.level.value if hasattr(f.level, "value") else f.level),
            code=f.code,
            field=f.field,
            message=f.message,
            created_at=f.created_at,
        )
        for f in (doc.validation_flags or [])
    ]

    # Events ordered oldest first
    sorted_events = sorted(doc.processing_events or [], key=lambda e: e.created_at)
    events_schema = [
        ProcessingEventSchema(
            id=e.id,
            stage=e.stage,
            message=e.message,
            duration_ms=e.duration_ms,
            created_at=e.created_at,
        )
        for e in sorted_events
    ]

    # Signed URL for preview if present
    preview_link = None
    if doc.preview_path:
        try:
            preview_link = signed_url(doc.preview_path, expires_seconds=600)
        except Exception:
            preview_link = None

    return DocumentDetail(
        id=doc.id,
        user_id=doc.user_id,
        batch_id=doc.batch_id,
        filename=doc.filename,
        ext=doc.ext,
        mime_type=doc.mime_type,
        size_bytes=doc.size_bytes,
        sha256=doc.sha256,
        page_count=doc.page_count,
        status=str(doc.status.value if hasattr(doc.status, "value") else doc.status),
        failure_stage=doc.failure_stage,
        failure_reason=doc.failure_reason,
        doc_type=doc.doc_type,
        read_method=doc.read_method,
        ocr_confidence=float(doc.ocr_confidence) if doc.ocr_confidence is not None else None,
        engine=doc.engine,
        ai_model=doc.ai_model,
        ai_input_tokens=doc.ai_input_tokens,
        ai_output_tokens=doc.ai_output_tokens,
        attempts=doc.attempts,
        processing_ms=doc.processing_ms,
        claimed_at=doc.claimed_at,
        processed_at=doc.processed_at,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
        fields=fields_schema,
        flags=flags_schema,
        events=events_schema,
        preview_url=preview_link,
    )
