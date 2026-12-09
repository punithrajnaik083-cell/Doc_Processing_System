from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from uuid import UUID

from app.db import get_db
from app.config import settings
from app.models import Document
from app.auth import get_current_user
from app.models import Document, User


router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/stats")
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user_id = current_user.id

    # Count documents belonging to the development user
    total = db.query(func.count(Document.id)).filter(
        Document.user_id == user_id
    ).scalar() or 0

    valid = db.query(func.count(Document.id)).filter(
        Document.user_id == user_id,
        Document.status == "valid"
    ).scalar() or 0

    needs_review = db.query(func.count(Document.id)).filter(
        Document.user_id == user_id,
        Document.status == "needs_review"
    ).scalar() or 0

    failed = db.query(func.count(Document.id)).filter(
        Document.user_id == user_id,
        Document.status == "failed"
    ).scalar() or 0

    queued = db.query(func.count(Document.id)).filter(
        Document.user_id == user_id,
        Document.status == "queued"
    ).scalar() or 0

    processing = db.query(func.count(Document.id)).filter(
        Document.user_id == user_id,
        Document.status == "processing"
    ).scalar() or 0

    # Fetch recent failed documents
    failed_documents = (
        db.query(Document)
        .filter(
            Document.user_id == user_id,
            Document.status == "failed"
        )
        .order_by(Document.created_at.desc())
        .limit(5)
        .all()
    )

    recent_failures = [
        {
            "id": str(doc.id),
            "filename": doc.filename,
            "failure_reason": doc.failure_reason,
            "failure_stage": doc.failure_stage,
            "created_at": doc.created_at.isoformat() if doc.created_at else None,
        }
        for doc in failed_documents
    ]

    return {
        "total_documents": total,
        "valid": valid,
        "needs_review": needs_review,
        "failed": failed,
        "queued": queued,
        "processing": processing,
        "recent_failures": recent_failures,
    }