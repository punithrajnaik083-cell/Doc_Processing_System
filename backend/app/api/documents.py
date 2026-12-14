
"""Document upload, listing, detail, editing, retry, and deletion API endpoints."""

import hashlib
import uuid
from decimal import Decimal, InvalidOperation
from datetime import date, datetime, timezone
from typing import Optional
from uuid import UUID
from app.auth import get_current_user
from app.rate_limit import limiter

from fastapi import (
    APIRouter,   BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,

)
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.pipeline.runner import process_document, compute_financial_year
from app.config import settings
from app.db import get_db
from app.models import (
    Batch,
    Document,
    DocumentStatus,
    ExtractedField,
    FlagLevel,
    FieldEdit,
    ProcessingEvent,
    ValidationFlag,
    User
)
from app.pipeline.intake import check_file
from app.pipeline.validate import ValidationContext, validate, decide_status
from app.schemas import (
    BankStatementSchema,
    DocumentDetail,
    DocumentListResponse,
    DocumentSummary,
    DocumentFieldEditRequest,
    ExtractedFieldsSchema,
    ProcessingEventSchema,
    ValidationFlagSchema,
)
from app.storage import signed_url, upload, delete as delete_storage


router = APIRouter(prefix="/api/documents", tags=["documents"])


# =========================================================
# HELPER FUNCTIONS
# =========================================================


def _to_document_summary(doc: Document) -> DocumentSummary:
    """Convert a Document model into a DocumentSummary."""

    fields = doc.extracted_fields
    flags = doc.validation_flags or []

    error_count = sum(
        1 for f in flags
        if f.level == FlagLevel.ERROR or f.level == "error"
    )

    warning_count = sum(
        1 for f in flags
        if f.level == FlagLevel.WARNING or f.level == "warning"
    )

    return DocumentSummary(
        id=doc.id,
        filename=doc.filename,
        status=str(
            doc.status.value if hasattr(doc.status, "value") else doc.status
        ),
        doc_type=doc.doc_type,
        vendor_name=fields.vendor_name if fields else None,
        doc_no=fields.doc_no if fields else None,
        doc_date=fields.doc_date.isoformat() if fields and fields.doc_date else None,
        total=str(fields.total) if fields and fields.total is not None else None,
        error_count=error_count,
        warning_count=warning_count,
        created_at=doc.created_at,
        failure_reason=doc.failure_reason,
    )


def _get_owned_document(
    db: Session,
    document_id: UUID,
    user_id: UUID,
):
    """Retrieve a document belonging to the configured development user."""

    return (
        db.query(Document)
        .options(
            joinedload(Document.extracted_fields),
            joinedload(Document.validation_flags),
            joinedload(Document.processing_events),
        )
        .filter(
            Document.id == document_id,
            Document.user_id == user_id,
        )
        .first()
    )


def _stringify_edit_value(value):
    """Convert values into consistent strings for edit history."""

    if value is None:
        return None

    if isinstance(value, (date, datetime)):
        return value.isoformat()

    return str(value)


EDITABLE_FIELD_TYPES = {
    "doc_no": str,
    "doc_date": date,
    "vendor_name": str,
    "vendor_gstin": str,
    "buyer_name": str,
    "buyer_gstin": str,
    "place_of_supply": str,
    "subtotal": Decimal,
    "cgst": Decimal,
    "sgst": Decimal,
    "igst": Decimal,
    "round_off": Decimal,
    "total": Decimal,
    "currency": str,
}


def _convert_edit_value(field_name: str, value):
    """Convert an incoming field value into its database type."""

    expected_type = EDITABLE_FIELD_TYPES[field_name]

    if value is None:
        return None

    if expected_type is str:
        converted = str(value).strip()
        return converted if converted else None

    if expected_type is date:
        try:
            return date.fromisoformat(str(value).strip())
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"{field_name} must use YYYY-MM-DD format.",
            )

    if expected_type is Decimal:
        try:
            converted = Decimal(str(value).strip())
        except (InvalidOperation, ValueError):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"{field_name} must be a valid number.",
            )

        if not converted.is_finite():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"{field_name} must be a finite number.",
            )

        return converted

    return value


def _field_values(ef: ExtractedField) -> dict:
    """Build the field dictionary used by the validation engine."""

    return {
        "doc_no": ef.doc_no,
        "doc_date": ef.doc_date.isoformat() if ef.doc_date else None,
        "vendor_name": ef.vendor_name,
        "vendor_gstin": ef.vendor_gstin,
        "buyer_name": ef.buyer_name,
        "buyer_gstin": ef.buyer_gstin,
        "place_of_supply": ef.place_of_supply,
        "subtotal": str(ef.subtotal) if ef.subtotal is not None else None,
        "cgst": str(ef.cgst) if ef.cgst is not None else None,
        "sgst": str(ef.sgst) if ef.sgst is not None else None,
        "igst": str(ef.igst) if ef.igst is not None else None,
        "round_off": str(ef.round_off) if ef.round_off is not None else None,
        "total": str(ef.total) if ef.total is not None else None,
        "currency": ef.currency,
    }


# =========================================================
# REVALIDATION
# =========================================================


def _revalidate_document(
    db: Session,
    doc: Document,
    ef: ExtractedField,
    edited_fields: list[str],
):
    """Rerun validation after manual edits."""

    fields = _field_values(ef)

    # Recalculate financial year.
    if ef.doc_date:
        ef.financial_year = compute_financial_year(ef.doc_date)
    else:
        ef.financial_year = None

    # -----------------------------------------------------
    # Duplicate invoice detection
    # -----------------------------------------------------

    duplicate_of = None

    if ef.doc_no and ef.financial_year:

        duplicate_query = (
            db.query(Document)
            .join(
                ExtractedField,
                Document.id == ExtractedField.document_id,
            )
            .filter(
                Document.id != doc.id,
                Document.user_id == doc.user_id,
                ExtractedField.doc_no == ef.doc_no,
                ExtractedField.financial_year == ef.financial_year,
            )
        )

        if ef.vendor_gstin:
            duplicate_query = duplicate_query.filter(
                ExtractedField.vendor_gstin == ef.vendor_gstin
            )
        elif ef.vendor_name:
            duplicate_query = duplicate_query.filter(
                ExtractedField.vendor_name == ef.vendor_name
            )

        duplicate = duplicate_query.first()

        if duplicate:
            duplicate_of = duplicate.filename

    # -----------------------------------------------------
    # Duplicate file detection
    # -----------------------------------------------------

    same_file_as = None

    if doc.sha256:

        same_file_query = db.query(Document).filter(
            Document.id != doc.id,
            Document.user_id == doc.user_id,
            Document.sha256 == doc.sha256,
        )

        same_file = same_file_query.first()

        if same_file:
            same_file_as = same_file.filename

    # -----------------------------------------------------
    # Validation context
    # -----------------------------------------------------

    ctx = ValidationContext(
        doc_type=doc.doc_type or "invoice",
        read_method=doc.read_method,
        ocr_confidence=(
            float(doc.ocr_confidence)
            if doc.ocr_confidence is not None
            else None
        ),
        corrected_fields=edited_fields,
        ai_note=ef.ai_note,
        duplicate_of=duplicate_of,
        same_file_as=same_file_as,
    )

    # Run the existing validation engine.
    new_flags = validate(fields, ctx)

    # -----------------------------------------------------
    # Replace existing validation flags
    # -----------------------------------------------------

    db.query(ValidationFlag).filter(
        ValidationFlag.document_id == doc.id
    ).delete(synchronize_session=False)

    for flag in new_flags:

        flag_level = (
            flag.level.value
            if hasattr(flag.level, "value")
            else str(flag.level)
        )

        db.add(
            ValidationFlag(
                document_id=doc.id,
                level=FlagLevel(flag_level.lower()),
                code=flag.code,
                field=flag.field,
                message=flag.message,
            )
        )

    # -----------------------------------------------------
    # Update document status
    # -----------------------------------------------------

    doc.status = decide_status(new_flags)
    doc.failure_stage = None
    doc.failure_reason = None

    # Update extracted field timestamp.
    ef.updated_at = datetime.now(timezone.utc)

    # Record validation event.
    db.add(
        ProcessingEvent(
            document_id=doc.id,
            stage="manual_edit_validation",
            message=(
                "Document revalidated after manual editing: "
                + ", ".join(edited_fields)
            ),
        )
    )

    return new_flags


# =========================================================
# UPLOAD DOCUMENTS
# =========================================================


@router.post(
    "",
    response_model=list[DocumentSummary],
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("30/minute")
async def upload_documents(
    request: Request,
    response: Response,
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
    batch_name: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Upload documents, perform intake checks, and queue processing."""

    if len(files) > 50:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot upload more than 50 files at once.",
        )

    user_id = current_user.id
    batch_id: Optional[UUID] = None

    if batch_name and batch_name.strip():
      new_batch = Batch(
        user_id=user_id,
        name=batch_name.strip(),
        )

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

            content_type = (
                intake_res.mime_type
                or file.content_type
                or "application/octet-stream"
            )

            try:
                upload(storage_path, content, content_type)

            except Exception as e:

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

                db.add(
                    ProcessingEvent(
                        document_id=doc_id,
                        stage="storage",
                        message=f"Storage upload error: {str(e)}",
                    )
                )

                db.commit()

                db.refresh(doc)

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

            db.add(
                ProcessingEvent(
                    document_id=doc_id,
                    stage="intake",
                    message=event_msg,
                )
            )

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
                doc_type="Unknown",
                failure_stage="intake",
                failure_reason=intake_res.reason,
            )

            db.add(doc)

            db.add(
                ProcessingEvent(
                    document_id=doc_id,
                    stage="intake",
                    message=intake_res.reason or "Intake failed",
                )
            )

        db.commit()
        db.refresh(doc)

        if intake_res.ok and doc.status == DocumentStatus.QUEUED.value:
            background_tasks.add_task(process_document, doc.id)

        results.append(_to_document_summary(doc))

    return results


# =========================================================
# LIST DOCUMENTS
# =========================================================


@router.get("", response_model=DocumentListResponse)
def list_documents(
    status: Optional[str] = Query(None),
    batch_id: Optional[UUID] = Query(None),
    q: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """List documents with filtering and pagination."""

    user_id = current_user.id

    query = (
        db.query(Document)
        .outerjoin(
            ExtractedField,
            Document.id == ExtractedField.document_id,
        )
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

    total = (
        query.with_entities(func.count(func.distinct(Document.id)))
        .scalar()
        or 0
    )

    documents = (
        query.order_by(Document.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    items = [_to_document_summary(d) for d in documents]

    return DocumentListResponse(
        items=items,
        total=total,
    )


# =========================================================
# DOCUMENT DETAILS
# =========================================================


@router.get("/{id}", response_model=DocumentDetail)
def get_document_detail(
    id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve document details, fields, flags, events, and preview."""

    doc = _get_owned_document(db, id, current_user.id)

    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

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
            tracking_number=ef.tracking_number,
            transporter=ef.transporter,
            financial_year=ef.financial_year,
            sources=ef.sources or {},
            ai_note=ef.ai_note,
        )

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

    sorted_events = sorted(
        doc.processing_events or [],
        key=lambda e: e.created_at,
    )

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
    bank_statement_schema = None

    if doc.doc_type == "Bank Statement" and doc.extracted_fields:
        ai_raw = doc.extracted_fields.ai_raw or {}

        bank_statement_schema = BankStatementSchema(
            account_holder=ai_raw.get("account_holder"),
            account_number=ai_raw.get("account_number"),
            statement_period_start=ai_raw.get("statement_period_start"),
            statement_period_end=ai_raw.get("statement_period_end"),
            opening_balance=ai_raw.get("opening_balance"),
            closing_balance=ai_raw.get("closing_balance"),
            transactions=ai_raw.get("transactions") or [],
        )

    preview_link = None

    if doc.preview_path:
        try:
            preview_link = signed_url(
                doc.preview_path,
                expires_seconds=600,
            )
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
        status=str(
            doc.status.value if hasattr(doc.status, "value") else doc.status
        ),
        failure_stage=doc.failure_stage,
        failure_reason=doc.failure_reason,
        doc_type=doc.doc_type,
        read_method=doc.read_method,
        ocr_confidence=(
            float(doc.ocr_confidence)
            if doc.ocr_confidence is not None
            else None
        ),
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
        bank_statement=bank_statement_schema,
        flags=flags_schema,
        events=events_schema,
        preview_url=preview_link,
    )


# =========================================================
# EDIT EXTRACTED FIELDS AND REVALIDATE
# =========================================================

@router.patch("/{id}/fields", response_model=DocumentDetail)
def edit_document_fields(
    id: UUID,
    payload: DocumentFieldEditRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Edit extracted fields, record edit history, and revalidate."""

    user_id = current_user.id

    doc = _get_owned_document(db, id, user_id)

    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    ef = doc.extracted_fields

    if not ef:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This document has no extracted fields to edit.",
        )

    changes = payload.model_dump(exclude_unset=True)

    if not changes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields were supplied for editing.",
        )

    unsupported = set(changes) - set(EDITABLE_FIELD_TYPES)

    if unsupported:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported fields: {sorted(unsupported)}",
        )

    edited_fields = []

    try:

        for field_name, incoming_value in changes.items():

            new_value = _convert_edit_value(
                field_name,
                incoming_value,
            )

            old_value = getattr(ef, field_name)

            # Skip unchanged values.
            if old_value == new_value:
                continue

            old_text = _stringify_edit_value(old_value)
            new_text = _stringify_edit_value(new_value)

            # Save the edit history.
            db.add(
                FieldEdit(
                    document_id=doc.id,
                    field=field_name,
                    old_value=old_text,
                    new_value=new_text,
                    edited_by=user_id,
                )
            )

            # Update the extracted field.
            setattr(ef, field_name, new_value)

            edited_fields.append(field_name)

        if not edited_fields:
            return get_document_detail(id, db)

        # Recalculate financial year.
        if ef.doc_date:
            ef.financial_year = compute_financial_year(ef.doc_date)
        else:
            ef.financial_year = None

        # Run validation again.
        _revalidate_document(
            db,
            doc,
            ef,
            edited_fields,
        )

        # Record manual editing event.
        db.add(
            ProcessingEvent(
                document_id=doc.id,
                stage="manual_edit",
                message=(
                    "Fields manually edited: "
                    + ", ".join(edited_fields)
                ),
            )
        )

        db.commit()

        db.refresh(doc)
        db.refresh(ef)

    except HTTPException:
        db.rollback()
        raise

    except Exception as exc:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to edit document: {str(exc)}",
        )

    return get_document_detail(id, db, current_user)


# =========================================================
# GET EDIT HISTORY
# =========================================================


@router.get("/{id}/edits")
def get_document_edit_history(
    id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return the manual edit history of a document."""

    user_id = current_user.id

    doc = _get_owned_document(db, id, user_id)

    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    edits = (
        db.query(FieldEdit)
        .filter(FieldEdit.document_id == id)
         .order_by(FieldEdit.edited_at.desc())
        .all()
    )

    return {
        "document_id": str(id),
        "total_edits": len(edits),
        "edits": [
            {
                "id": str(edit.id),
                "field": edit.field,
                "old_value": edit.old_value,
                "new_value": edit.new_value,
                "edited_by": (
                    str(edit.edited_by)
                    if edit.edited_by
                    else None
                ),
                "edited_at": (
                    edit.edited_at.isoformat()
                    if edit.edited_at
                    else None
                ),
            }
            for edit in edits
        ],
    }


# =========================================================
# RETRY FAILED DOCUMENT
# =========================================================


@router.post("/{id}/retry")
def retry_document_processing(
    id: UUID,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Queue processing again for a failed document."""

    user_id = current_user.id

    doc = _get_owned_document(db, id, user_id)

    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    current_status = (
        doc.status.value
        if hasattr(doc.status, "value")
        else str(doc.status)
    )

    if current_status != DocumentStatus.FAILED.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only failed documents can be retried.",
        )

    if not doc.storage_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This document has no stored original file to retry.",
        )

    doc.status = DocumentStatus.QUEUED.value
    doc.failure_stage = None
    doc.failure_reason = None

    db.add(
        ProcessingEvent(
            document_id=doc.id,
            stage="retry",
            message="Processing retry requested.",
        )
    )

    db.commit()

    background_tasks.add_task(process_document, doc.id)

    return {
        "message": "Document processing retry queued.",
        "document_id": str(doc.id),
        "status": "queued",
    }


# =========================================================
# DELETE DOCUMENT
# =========================================================


@router.delete("/{id}")
@router.delete("/{id}")
def delete_document(
    id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a document and its stored original and preview files."""

    user_id = current_user.id

    doc = _get_owned_document(db, id, user_id)

    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    paths_to_delete = []

    if doc.storage_path:
        paths_to_delete.append(doc.storage_path)

    if doc.preview_path and doc.preview_path not in paths_to_delete:
        paths_to_delete.append(doc.preview_path)

    # Delete storage objects first.
    try:

        if paths_to_delete:
            delete_storage(paths_to_delete)

    except Exception as exc:

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "Storage deletion failed. "
                f"Database record was not deleted: {str(exc)}"
            ),
        )

    # Delete database record.
    try:

        db.delete(doc)
        db.commit()

    except Exception as exc:

        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database deletion failed: {str(exc)}",
        )

    return {
        "message": "Document deleted successfully.",
        "document_id": str(id),
    }
