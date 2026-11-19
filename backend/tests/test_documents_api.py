from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.pipeline.intake import PDF_MAGIC, PNG_MAGIC

client = TestClient(app)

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
