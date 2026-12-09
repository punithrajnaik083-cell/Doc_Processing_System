import csv
import io
from decimal import Decimal

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Document, ExtractedField, User

from uuid import UUID
from app.auth import get_current_user



router = APIRouter(prefix="/api/export", tags=["export"])


def get_export_data(db: Session, user_id: UUID):

    documents = (
        db.query(Document, ExtractedField)
        .outerjoin(ExtractedField, Document.id == ExtractedField.document_id)
        .filter(Document.user_id == user_id)
        .order_by(Document.created_at.desc())
        .all()
    )

    rows = []

    for doc, fields in documents:
        rows.append({
            "Filename": doc.filename,
            "Status": doc.status,
            "Document Type": doc.doc_type or "",
            "Invoice Number": fields.doc_no if fields else "",
            "Invoice Date": fields.doc_date if fields else "",
            "Vendor Name": fields.vendor_name if fields else "",
            "Vendor GSTIN": fields.vendor_gstin if fields else "",
            "Buyer Name": fields.buyer_name if fields else "",
            "Buyer GSTIN": fields.buyer_gstin if fields else "",
            "Subtotal": str(fields.subtotal) if fields and fields.subtotal is not None else "",
            "CGST": str(fields.cgst) if fields and fields.cgst is not None else "",
            "SGST": str(fields.sgst) if fields and fields.sgst is not None else "",
            "IGST": str(fields.igst) if fields and fields.igst is not None else "",
            "Round Off": str(fields.round_off) if fields and fields.round_off is not None else "",
            "Total": str(fields.total) if fields and fields.total is not None else "",
            "Currency": fields.currency if fields else "INR",
            "Tracking Number": fields.tracking_number if fields else "",
            "Transporter": fields.transporter if fields else "",
            "Financial Year": fields.financial_year if fields else "",
            "Created At": doc.created_at.isoformat() if doc.created_at else "",
            "Failure Reason": doc.failure_reason or "",
        })

    return rows


@router.get("/csv")
def export_csv(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = get_export_data(db, current_user.id)

    output = io.StringIO()
    columns = list(rows[0].keys()) if rows else [
        "Filename", "Status", "Document Type", "Invoice Number",
        "Invoice Date", "Vendor Name", "Vendor GSTIN", "Buyer Name",
        "Buyer GSTIN", "Subtotal", "CGST", "SGST", "IGST",
        "Round Off", "Total", "Currency", "Tracking Number",
        "Transporter", "Financial Year", "Created At", "Failure Reason"
    ]

    writer = csv.DictWriter(output, fieldnames=columns)
    writer.writeheader()
    writer.writerows(rows)

    output.seek(0)

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=documents_export.csv"},
    )


@router.get("/excel")
def export_excel(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    import pandas as pd

    rows = get_export_data(db, current_user.id)
    

    rows = get_export_data(db)
    df = pd.DataFrame(rows)

    output = io.BytesIO()
    df.to_excel(output, index=False, engine="openpyxl")
    output.seek(0)

    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=documents_export.xlsx"},
    )