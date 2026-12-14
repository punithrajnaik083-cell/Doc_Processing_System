from unittest.mock import patch, MagicMock
from datetime import datetime, timezone
from uuid import UUID
from app.schemas import DocumentDetail
import pytest
from fastapi.testclient import TestClient
from decimal import Decimal
from app.main import app
from app.db import get_db
from app.auth import get_current_user
from app.pipeline.intake import PDF_MAGIC, PNG_MAGIC
from app.models import User, Document, ExtractedField, ValidationFlag, ProcessingEvent


client = TestClient(app)
TEST_USER = User(
    id=UUID("00000000-0000-0000-0000-000000000123"),
    email="api-test@example.com",
    password_hash="test-password-hash",
    full_name="API Test User",
    is_active=True,
)


@pytest.fixture(autouse=True)
def authenticate_test_user():
    previous_override = app.dependency_overrides.get(get_current_user)

    app.dependency_overrides[get_current_user] = lambda: TEST_USER

    yield

    if previous_override is None:
        app.dependency_overrides.pop(get_current_user, None)
    else:
        app.dependency_overrides[get_current_user] = previous_override



@pytest.fixture(autouse=True)
def mock_storage():
    with patch("app.api.documents.upload") as m_upload, \
         patch("app.api.documents.signed_url", return_value="https://signed-url.example/test.jpg"):
        yield m_upload

def test_upload_valid_pdf(mock_storage):
    files = [
        ("files", ("invoice.pdf", PDF_MAGIC + b"1.4 test invoice content %%EOF", "application/pdf"))
    ]
    response = client.post("/api/documents", files=files, data={"batch_name": "Test Batch"})
    assert response.status_code == 201
    data = response.json()
    assert len(data) == 1
    assert data[0]["filename"] == "invoice.pdf"
    assert data[0]["status"] == "queued"
    mock_storage.assert_called_once()

def test_upload_invalid_type():
    files = [
        ("files", ("contract.docx", b"word doc binary content", "application/vnd.openxmlformats"))
    ]
    response = client.post("/api/documents", files=files)
    assert response.status_code == 201
    data = response.json()
    assert len(data) == 1
    assert data[0]["filename"] == "contract.docx"
    assert data[0]["status"] == "failed"
    assert "Unsupported file type (.docx)" in data[0]["failure_reason"]

def test_upload_renamed_fake_pdf():
    files = [
        ("files", ("fake.pdf", b"this is not a pdf file", "application/pdf"))
    ]
    response = client.post("/api/documents", files=files)
    assert response.status_code == 201
    data = response.json()
    assert len(data) == 1
    assert data[0]["status"] == "failed"
    assert "content doesn't match its .pdf extension" in data[0]["failure_reason"]

def test_list_documents():
    response = client.get("/api/documents")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert isinstance(data["items"], list)

def test_get_document_404():
    response = client.get("/api/documents/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404

def test_upload_rejects_more_than_50_files():
    files = [
        (
            "files",
            (
                f"invoice-{i}.pdf",
                PDF_MAGIC + b"1.4 test invoice content %%EOF",
                "application/pdf",
            ),
        )
        for i in range(51)
    ]

    response = client.post(
        "/api/documents",
        files=files,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Cannot upload more than 50 files at once."
    )

def test_get_document_not_owned_by_user():
    document_id = "00000000-0000-0000-0000-000000000456"

    with patch(
        "app.api.documents._get_owned_document",
        return_value=None,
    ) as mock_get:
        response = client.get(f"/api/documents/{document_id}")

    assert response.status_code == 404
    assert response.json()["detail"] == "Document not found."

    mock_get.assert_called_once()

def test_get_document_detail():
    now = datetime.now(timezone.utc)
    document_id = UUID("00000000-0000-0000-0000-000000000789")

    doc = Document(
        id=document_id,
        user_id=TEST_USER.id,
        filename="invoice.pdf",
        ext="pdf",
        mime_type="application/pdf",
        size_bytes=100,
        sha256="a" * 64,
        status="valid",
        created_at=now,
        updated_at=now,
        ai_input_tokens=0,
        ai_output_tokens=0,
        attempts=0,
        preview_path="test/preview.jpg",
    )

    with patch(
        "app.api.documents._get_owned_document",
        return_value=doc,
    ) as mock_get:
        response = client.get(f"/api/documents/{document_id}")

    assert response.status_code == 200

    data = response.json()
    assert data["id"] == str(document_id)
    assert data["filename"] == "invoice.pdf"
    assert data["status"] == "valid"
    assert data["preview_url"] == "https://signed-url.example/test.jpg"

    mock_get.assert_called_once()

def test_get_bank_statement_detail_includes_transactions():
    now = datetime.now(timezone.utc)
    document_id = UUID("00000000-0000-0000-0000-000000000795")

    ai_raw = {
        "account_holder": "Test Account Holder",
        "account_number": "1234567890",
        "statement_period_start": "01/11/2026",
        "statement_period_end": "30/11/2026",
        "opening_balance": 10000.0,
        "closing_balance": 9500.0,
        "transactions": [
            {
                "transaction_date": "05/11/2026",
                "description": "ATM Withdrawal",
                "debit": 500.0,
                "credit": None,
                "balance": 9500.0,
                "reference": "ATM001",
            }
        ],
    }

    extracted_fields = ExtractedField(
        document_id=document_id,
        ai_raw=ai_raw,
    )

    doc = Document(
        id=document_id,
        user_id=TEST_USER.id,
        filename="bank_statement.pdf",
        ext="pdf",
        mime_type="application/pdf",
        size_bytes=100,
        sha256="d" * 64,
        status="valid",
        doc_type="Bank Statement",
        created_at=now,
        updated_at=now,
        ai_input_tokens=0,
        ai_output_tokens=0,
        attempts=0,
        extracted_fields=extracted_fields,
    )

    with patch(
        "app.api.documents._get_owned_document",
        return_value=doc,
    ):
        response = client.get(f"/api/documents/{document_id}")

    assert response.status_code == 200

    data = response.json()
    bank = data["bank_statement"]

    assert bank["account_holder"] == "Test Account Holder"
    assert bank["account_number"] == "1234567890"
    assert bank["opening_balance"] == 10000.0
    assert bank["closing_balance"] == 9500.0
    assert len(bank["transactions"]) == 1
    assert bank["transactions"][0]["description"] == "ATM Withdrawal"
    assert bank["transactions"][0]["debit"] == 500.0
    assert bank["transactions"][0]["reference"] == "ATM001"

def test_get_document_detail_includes_flags_and_events():
    now = datetime.now(timezone.utc)
    document_id = UUID("00000000-0000-0000-0000-000000000790")

    flag = ValidationFlag(
        id=UUID("00000000-0000-0000-0000-000000000791"),
        document_id=document_id,
        level="warning",
        code="low_ocr_confidence",
        field="vendor_name",
        message="OCR confidence is low.",
        created_at=now,
    )

    event = ProcessingEvent(
        id=UUID("00000000-0000-0000-0000-000000000792"),
        document_id=document_id,
        stage="read",
        message="Document text extracted successfully.",
        duration_ms=250,
        created_at=now,
    )

    doc = Document(
        id=document_id,
        user_id=TEST_USER.id,
        filename="invoice.pdf",
        ext="pdf",
        mime_type="application/pdf",
        size_bytes=100,
        sha256="b" * 64,
        status="needs_review",
        created_at=now,
        updated_at=now,
        ai_input_tokens=0,
        ai_output_tokens=0,
        attempts=0,
        validation_flags=[flag],
        processing_events=[event],
    )

    with patch(
        "app.api.documents._get_owned_document",
        return_value=doc,
    ):
        response = client.get(f"/api/documents/{document_id}")

    assert response.status_code == 200

    data = response.json()
    assert len(data["flags"]) == 1
    assert data["flags"][0]["code"] == "low_ocr_confidence"
    assert data["flags"][0]["level"] == "warning"

    assert len(data["events"]) == 1
    assert data["events"][0]["stage"] == "read"
    assert data["events"][0]["duration_ms"] == 250

def test_get_document_detail_without_preview():
    now = datetime.now(timezone.utc)
    document_id = UUID("00000000-0000-0000-0000-000000000793")

    doc = Document(
        id=document_id,
        user_id=TEST_USER.id,
        filename="invoice.pdf",
        ext="pdf",
        mime_type="application/pdf",
        size_bytes=100,
        sha256="c" * 64,
        status="valid",
        created_at=now,
        updated_at=now,
        ai_input_tokens=0,
        ai_output_tokens=0,
        attempts=0,
        preview_path=None,
    )

    with patch(
        "app.api.documents._get_owned_document",
        return_value=doc,
    ):
        response = client.get(f"/api/documents/{document_id}")

    assert response.status_code == 200
    assert response.json()["preview_url"] is None

def test_delete_document_success():
    document_id = UUID("00000000-0000-0000-0000-000000000794")

    mock_db = MagicMock()
    doc = MagicMock()
    doc.storage_path = "documents/test/invoice.pdf"
    doc.preview_path = "documents/test/preview.jpg"

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=doc,
        ), patch("app.api.documents.delete_storage") as mock_delete:
            response = client.delete(f"/api/documents/{document_id}")
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 200
    assert response.json()["message"] == "Document deleted successfully."
    assert response.json()["document_id"] == str(document_id)

    mock_delete.assert_called_once_with([
        "documents/test/invoice.pdf",
        "documents/test/preview.jpg",
    ])
    mock_db.delete.assert_called_once_with(doc)
    mock_db.commit.assert_called_once()

def test_delete_document_storage_failure():
    document_id = UUID("00000000-0000-0000-0000-000000000795")

    mock_db = MagicMock()
    doc = MagicMock()
    doc.storage_path = "documents/test/invoice.pdf"
    doc.preview_path = "documents/test/preview.jpg"

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=doc,
        ), patch(
            "app.api.documents.delete_storage",
            side_effect=Exception("Storage unavailable"),
        ):
            response = client.delete(f"/api/documents/{document_id}")
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 500
    assert "Storage deletion failed" in response.json()["detail"]

    mock_db.delete.assert_not_called()
    mock_db.commit.assert_not_called()

def test_delete_document_not_found():
    document_id = UUID("00000000-0000-0000-0000-000000000796")

    mock_db = MagicMock()

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=None,
        ), patch("app.api.documents.delete_storage") as mock_delete:
            response = client.delete(f"/api/documents/{document_id}")
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 404
    assert response.json()["detail"] == "Document not found."

    mock_delete.assert_not_called()
    mock_db.delete.assert_not_called()
    mock_db.commit.assert_not_called()

def test_delete_document_database_failure():
    document_id = UUID("00000000-0000-0000-0000-000000000797")

    mock_db = MagicMock()
    mock_db.delete.side_effect = Exception("Database unavailable")

    doc = MagicMock()
    doc.storage_path = "documents/test/invoice.pdf"
    doc.preview_path = "documents/test/preview.jpg"

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=doc,
        ), patch("app.api.documents.delete_storage") as mock_delete:
            response = client.delete(f"/api/documents/{document_id}")
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 500
    assert "Database deletion failed" in response.json()["detail"]

    mock_delete.assert_called_once()
    mock_db.delete.assert_called_once_with(doc)
    mock_db.rollback.assert_called_once()

def test_edit_document_not_found():
    document_id = UUID("00000000-0000-0000-0000-000000000798")

    mock_db = MagicMock()

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=None,
        ):
            response = client.patch(
                f"/api/documents/{document_id}/fields",
                json={"vendor_name": "Updated Vendor"},
            )
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 404
    assert response.json()["detail"] == "Document not found."

def test_edit_document_without_extracted_fields():
    document_id = UUID("00000000-0000-0000-0000-000000000799")

    mock_db = MagicMock()
    doc = MagicMock()
    doc.extracted_fields = None

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=doc,
        ):
            response = client.patch(
                f"/api/documents/{document_id}/fields",
                json={"vendor_name": "Updated Vendor"},
            )
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "This document has no extracted fields to edit."
    )
def test_edit_document_empty_request():
    document_id = UUID("00000000-0000-0000-0000-000000000800")

    mock_db = MagicMock()
    doc = MagicMock()
    doc.extracted_fields = MagicMock()

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=doc,
        ):
            response = client.patch(
                f"/api/documents/{document_id}/fields",
                json={},
            )
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "No fields were supplied for editing."
    )

def test_edit_document_unsupported_field():
    document_id = UUID("00000000-0000-0000-0000-000000000801")

    mock_db = MagicMock()
    doc = MagicMock()
    doc.extracted_fields = MagicMock()

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=doc,
        ):
            response = client.patch(
                f"/api/documents/{document_id}/fields",
                json={"unknown_field": "some value"},
            )
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "No fields were supplied for editing."
    )

def test_edit_document_invalid_date():
    document_id = UUID("00000000-0000-0000-0000-000000000802")

    mock_db = MagicMock()
    doc = MagicMock()
    doc.extracted_fields = MagicMock()
    doc.extracted_fields.doc_date = None

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=doc,
        ):
            response = client.patch(
                f"/api/documents/{document_id}/fields",
                json={"doc_date": "31-12-2026"},
            )
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "doc_date must use YYYY-MM-DD format."
    )

    mock_db.rollback.assert_called_once()

def test_edit_document_invalid_amount():
    document_id = UUID("00000000-0000-0000-0000-000000000803")

    mock_db = MagicMock()
    doc = MagicMock()
    doc.extracted_fields = MagicMock()
    doc.extracted_fields.total = None

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=doc,
        ):
            response = client.patch(
                f"/api/documents/{document_id}/fields",
                json={"total": "abc"},
            )
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 400
    assert "total must be a valid number." in response.json()["detail"]

    mock_db.rollback.assert_called_once()


def test_edit_document_success():
    document_id = UUID("00000000-0000-0000-0000-000000000804")

    mock_db = MagicMock()

    extracted_fields = ExtractedField(
        document_id=document_id,
        vendor_name="Old Vendor",
        doc_date=None,
        financial_year=None,
    )

    doc = MagicMock()
    doc.id = document_id
    doc.extracted_fields = extracted_fields
    doc.preview_path = None
    doc.validation_flags = []
    doc.processing_events = []
    doc.field_edits = []

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=doc,
        ), patch(
            "app.api.documents._revalidate_document",
        ), patch(
            "app.api.documents.get_document_detail",
            return_value={
                "id": document_id,
                "user_id": TEST_USER.id,
                "filename": "test.pdf",
                "ext": ".pdf",
                "mime_type": "application/pdf",
                "size_bytes": 1024,
                "sha256": "test-sha256",
                "status": "valid",
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            },
        ):
            response = client.patch(
                f"/api/documents/{document_id}/fields",
                json={"vendor_name": "New Vendor"},
            )
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 200
    assert extracted_fields.vendor_name == "New Vendor"

    mock_db.add.assert_called()

    field_edit = next(
        call.args[0]
        for call in mock_db.add.call_args_list
        if call.args[0].__class__.__name__ == "FieldEdit"
    )

    assert field_edit.document_id == document_id
    assert field_edit.field == "vendor_name"
    assert field_edit.old_value == "Old Vendor"
    assert field_edit.new_value == "New Vendor"
    assert field_edit.edited_by == TEST_USER.id

    mock_db.commit.assert_called_once()
def test_edit_document_unchanged_value():
    document_id = UUID("00000000-0000-0000-0000-000000000805")

    mock_db = MagicMock()

    extracted_fields = ExtractedField(
        document_id=document_id,
        vendor_name="Existing Vendor",
        doc_date=None,
        financial_year=None,
    )

    doc = MagicMock()
    doc.id = document_id
    doc.extracted_fields = extracted_fields

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=doc,
        ), patch(
            "app.api.documents.get_document_detail",
            return_value={
                "id": document_id,
                "user_id": TEST_USER.id,
                "filename": "test.pdf",
                "ext": ".pdf",
                "mime_type": "application/pdf",
                "size_bytes": 1024,
                "sha256": "test-sha256",
                "status": "valid",
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            },
        ) as mock_detail:
            response = client.patch(
                f"/api/documents/{document_id}/fields",
                json={"vendor_name": "Existing Vendor"},
            )
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 200
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_called()
    mock_detail.assert_called_once()

def test_edit_document_multiple_fields():
    document_id = UUID("00000000-0000-0000-0000-000000000806")

    mock_db = MagicMock()

    extracted_fields = ExtractedField(
        document_id=document_id,
        vendor_name="Old Vendor",
        doc_no="INV-001",
        doc_date=None,
        financial_year=None,
    )

    doc = MagicMock()
    doc.id = document_id
    doc.extracted_fields = extracted_fields

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=doc,
        ), patch(
            "app.api.documents._revalidate_document",
        ) as mock_revalidate, patch(
            "app.api.documents.get_document_detail",
            return_value={
                "id": document_id,
                "user_id": TEST_USER.id,
                "filename": "test.pdf",
                "ext": ".pdf",
                "mime_type": "application/pdf",
                "size_bytes": 1024,
                "sha256": "test-sha256",
                "status": "valid",
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            },
        ):
            response = client.patch(
                f"/api/documents/{document_id}/fields",
                json={
                    "vendor_name": "New Vendor",
                    "doc_no": "INV-002",
                },
            )
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 200
    assert extracted_fields.vendor_name == "New Vendor"
    assert extracted_fields.doc_no == "INV-002"

    field_edits = [
        call.args[0]
        for call in mock_db.add.call_args_list
        if call.args[0].__class__.__name__ == "FieldEdit"
    ]

    assert len(field_edits) == 2
    assert {edit.field for edit in field_edits} == {"vendor_name", "doc_no"}
    mock_db.commit.assert_called_once()
    mock_revalidate.assert_called_once_with(
        mock_db,
        doc,
        extracted_fields,
        ["doc_no", "vendor_name"],
    )
def test_edit_document_date_success():
    document_id = UUID("00000000-0000-0000-0000-000000000807")

    mock_db = MagicMock()

    extracted_fields = ExtractedField(
        document_id=document_id,
        vendor_name="Test Vendor",
        doc_date=None,
        financial_year=None,
    )

    doc = MagicMock()
    doc.id = document_id
    doc.extracted_fields = extracted_fields

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=doc,
        ), patch(
            "app.api.documents._revalidate_document",
        ) as mock_revalidate, patch(
            "app.api.documents.get_document_detail",
            return_value={
                "id": document_id,
                "user_id": TEST_USER.id,
                "filename": "test.pdf",
                "ext": ".pdf",
                "mime_type": "application/pdf",
                "size_bytes": 1024,
                "sha256": "test-sha256",
                "status": "valid",
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            },
        ):
            response = client.patch(
                f"/api/documents/{document_id}/fields",
                json={"doc_date": "2026-12-08"},
            )
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 200
    assert extracted_fields.doc_date.isoformat() == "2026-12-08"
    assert extracted_fields.financial_year == "2026-27"
    mock_db.commit.assert_called_once()
    mock_revalidate.assert_called_once_with(
        mock_db,
        doc,
        extracted_fields,
        ["doc_date"],
    )

def test_edit_document_amount_success():
    document_id = UUID("00000000-0000-0000-0000-000000000808")

    mock_db = MagicMock()

    extracted_fields = ExtractedField(
        document_id=document_id,
        vendor_name="Test Vendor",
        total=Decimal("1000.00"),
        doc_date=None,
        financial_year=None,
    )

    doc = MagicMock()
    doc.id = document_id
    doc.extracted_fields = extracted_fields

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=doc,
        ), patch(
            "app.api.documents._revalidate_document",
        ) as mock_revalidate, patch(
            "app.api.documents.get_document_detail",
            return_value={
                "id": document_id,
                "user_id": TEST_USER.id,
                "filename": "test.pdf",
                "ext": ".pdf",
                "mime_type": "application/pdf",
                "size_bytes": 1024,
                "sha256": "test-sha256",
                "status": "valid",
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            },
        ):
            response = client.patch(
                f"/api/documents/{document_id}/fields",
                json={"total": "12345.67"},
            )
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 200
    assert extracted_fields.total == Decimal("12345.67")
    mock_db.commit.assert_called_once()
    mock_revalidate.assert_called_once_with(
        mock_db,
        doc,
        extracted_fields,
        ["total"],
    )


def test_edit_document_database_failure():
    document_id = UUID("00000000-0000-0000-0000-000000000809")

    mock_db = MagicMock()
    mock_db.commit.side_effect = Exception("Database unavailable")

    extracted_fields = ExtractedField(
        document_id=document_id,
        vendor_name="Old Vendor",
        doc_date=None,
        financial_year=None,
    )

    doc = MagicMock()
    doc.id = document_id
    doc.extracted_fields = extracted_fields

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=doc,
        ), patch(
            "app.api.documents._revalidate_document",
        ):
            response = client.patch(
                f"/api/documents/{document_id}/fields",
                json={"vendor_name": "New Vendor"},
            )
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 500
    assert "Failed to edit document" in response.json()["detail"]
    mock_db.commit.assert_called_once()
    mock_db.rollback.assert_called_once()

def test_edit_document_revalidation_failure():
    document_id = UUID("00000000-0000-0000-0000-000000000810")

    mock_db = MagicMock()

    extracted_fields = ExtractedField(
        document_id=document_id,
        vendor_name="Old Vendor",
        doc_date=None,
        financial_year=None,
    )

    doc = MagicMock()
    doc.id = document_id
    doc.extracted_fields = extracted_fields

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=doc,
        ), patch(
            "app.api.documents._revalidate_document",
            side_effect=Exception("Revalidation failed"),
        ):
            response = client.patch(
                f"/api/documents/{document_id}/fields",
                json={"vendor_name": "New Vendor"},
            )
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 500
    assert "Failed to edit document" in response.json()["detail"]
    mock_db.rollback.assert_called_once()
    mock_db.commit.assert_not_called()

def test_edit_document_clears_financial_year_without_date():
    document_id = UUID("00000000-0000-0000-0000-000000000811")

    mock_db = MagicMock()

    extracted_fields = ExtractedField(
        document_id=document_id,
        vendor_name="Old Vendor",
        doc_date=None,
        financial_year="2026-27",
    )

    doc = MagicMock()
    doc.id = document_id
    doc.extracted_fields = extracted_fields

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=doc,
        ), patch(
            "app.api.documents._revalidate_document",
        ), patch(
            "app.api.documents.get_document_detail",
            return_value=DocumentDetail(
                id=document_id,
                user_id=TEST_USER.id,
                filename="test.pdf",
                ext="pdf",
                mime_type="application/pdf",
                size_bytes=1024,
                sha256="a" * 64,
                status="needs_review",
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            ),
        ):
            response = client.patch(
                f"/api/documents/{document_id}/fields",
                json={"vendor_name": "New Vendor"},
            )
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 200
    assert extracted_fields.financial_year is None
    mock_db.commit.assert_called_once()


def test_get_document_edit_history_success():
    document_id = UUID("00000000-0000-0000-0000-000000000812")
    edit_id_1 = UUID("00000000-0000-0000-0000-000000000813")
    edit_id_2 = UUID("00000000-0000-0000-0000-000000000814")

    mock_db = MagicMock()

    edit_1 = MagicMock()
    edit_1.id = edit_id_1
    edit_1.field = "vendor_name"
    edit_1.old_value = "Old Vendor"
    edit_1.new_value = "New Vendor"
    edit_1.edited_by = TEST_USER.id
    edit_1.edited_at = datetime(2026, 12, 8, 10, 0, tzinfo=timezone.utc)

    edit_2 = MagicMock()
    edit_2.id = edit_id_2
    edit_2.field = "total"
    edit_2.old_value = "1000.00"
    edit_2.new_value = "1200.00"
    edit_2.edited_by = TEST_USER.id
    edit_2.edited_at = datetime(2026, 12, 8, 11, 0, tzinfo=timezone.utc)

    mock_query = mock_db.query.return_value
    mock_query.filter.return_value = mock_query
    mock_query.order_by.return_value.all.return_value = [edit_2, edit_1]

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=MagicMock(id=document_id),
        ):
            response = client.get(f"/api/documents/{document_id}/edits")
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 200

    data = response.json()
    assert data["document_id"] == str(document_id)
    assert data["total_edits"] == 2
    assert len(data["edits"]) == 2

    assert data["edits"][0]["field"] == "total"
    assert data["edits"][0]["old_value"] == "1000.00"
    assert data["edits"][0]["new_value"] == "1200.00"

    assert data["edits"][1]["field"] == "vendor_name"
    assert data["edits"][1]["old_value"] == "Old Vendor"
    assert data["edits"][1]["new_value"] == "New Vendor"
    mock_query.order_by.assert_called_once()
    assert "DESC" in str(mock_query.order_by.call_args.args[0]).upper()


def test_get_document_edit_history_empty():
    document_id = UUID("00000000-0000-0000-0000-000000000815")

    mock_db = MagicMock()

    mock_query = mock_db.query.return_value
    mock_query.filter.return_value = mock_query
    mock_query.order_by.return_value.all.return_value = []

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=MagicMock(id=document_id),
        ):
            response = client.get(f"/api/documents/{document_id}/edits")
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 200

    data = response.json()
    assert data["document_id"] == str(document_id)
    assert data["total_edits"] == 0
    assert data["edits"] == []

def test_retry_document_processing_success():
    document_id = UUID("00000000-0000-0000-0000-000000000817")

    mock_db = MagicMock()

    mock_doc = MagicMock()
    mock_doc.id = document_id
    mock_doc.status = "failed"
    mock_doc.storage_path = "documents/test-invoice.pdf"
    mock_doc.failure_stage = "extraction"
    mock_doc.failure_reason = "Previous processing failed."

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=mock_doc,
        ), patch(
            "app.api.documents.process_document",
        ) as mock_process:
            response = client.post(
                f"/api/documents/{document_id}/retry"
            )
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 200

    data = response.json()
    assert data["document_id"] == str(document_id)
    assert data["status"] == "queued"

    assert mock_doc.status == "queued"
    assert mock_doc.failure_stage is None
    assert mock_doc.failure_reason is None

    mock_db.commit.assert_called_once()
    mock_process.assert_called_once_with(document_id)

def test_retry_document_processing_not_failed():
    document_id = UUID("00000000-0000-0000-0000-000000000818")

    mock_db = MagicMock()

    mock_doc = MagicMock()
    mock_doc.id = document_id
    mock_doc.status = "valid"
    mock_doc.storage_path = "documents/test-invoice.pdf"

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=mock_doc,
        ):
            response = client.post(
                f"/api/documents/{document_id}/retry"
            )
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 400
    assert response.json()["detail"] == "Only failed documents can be retried."

    mock_db.commit.assert_not_called()

def test_retry_document_processing_missing_storage_path():
    document_id = UUID("00000000-0000-0000-0000-000000000819")

    mock_db = MagicMock()

    mock_doc = MagicMock()
    mock_doc.id = document_id
    mock_doc.status = "failed"
    mock_doc.storage_path = None

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=mock_doc,
        ):
            response = client.post(
                f"/api/documents/{document_id}/retry"
            )
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "This document has no stored original file to retry."
    )

    mock_db.commit.assert_not_called()

def test_retry_document_processing_not_found():
    document_id = UUID("00000000-0000-0000-0000-000000000820")

    mock_db = MagicMock()

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        with patch(
            "app.api.documents._get_owned_document",
            return_value=None,
        ):
            response = client.post(
                f"/api/documents/{document_id}/retry"
            )
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

    assert response.status_code == 404
    assert response.json()["detail"] == "Document not found."

    mock_db.commit.assert_not_called()
