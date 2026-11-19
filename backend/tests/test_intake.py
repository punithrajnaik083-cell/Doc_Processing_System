import pytest
from app.pipeline.intake import check_file, PDF_MAGIC, PNG_MAGIC, JPEG_MAGIC

MAX_20MB = 20 * 1024 * 1024

def test_empty_file():
    res = check_file("invoice.pdf", b"", MAX_20MB)
    assert not res.ok
    assert res.reason == "The file is empty."
    assert res.ext == "pdf"

def test_unsupported_extension():
    res = check_file("agreement.docx", b"dummy content", MAX_20MB)
    assert not res.ok
    assert res.reason == "Unsupported file type (.docx). Upload a PDF, JPG or PNG."

    res_txt = check_file("notes.txt", b"some text", MAX_20MB)
    assert not res_txt.ok
    assert res_txt.reason == "Unsupported file type (.txt). Upload a PDF, JPG or PNG."

def test_file_too_large():
    # 21 MB
    big_data = b"%PDF-" + b"x" * (21 * 1024 * 1024)
    res = check_file("large.pdf", big_data, MAX_20MB)
    assert not res.ok
    assert "File is 21.0 MB. The limit is 20 MB." in res.reason

def test_mismatched_magic_bytes():
    # Text file renamed to .pdf
    res = check_file("fake.pdf", b"This is just plain text", MAX_20MB)
    assert not res.ok
    assert res.reason == "The file's content doesn't match its .pdf extension. It may be renamed or damaged."

    # PNG bytes saved as .jpg
    res_jpg = check_file("mismatch.jpg", PNG_MAGIC + b"random", MAX_20MB)
    assert not res_jpg.ok
    assert res_jpg.reason == "The file's content doesn't match its .jpg extension. It may be renamed or damaged."

def test_valid_pdf():
    valid_pdf_bytes = PDF_MAGIC + b"1.4 some valid pdf content %%EOF"
    res = check_file("bill.pdf", valid_pdf_bytes, MAX_20MB)
    assert res.ok
    assert res.ext == "pdf"
    assert res.mime_type == "application/pdf"
    assert res.reason is None

def test_valid_png():
    valid_png_bytes = PNG_MAGIC + b"IHDR some png chunks"
    res = check_file("receipt.png", valid_png_bytes, MAX_20MB)
    assert res.ok
    assert res.ext == "png"
    assert res.mime_type == "image/png"
    assert res.reason is None

def test_valid_jpeg():
    valid_jpg_bytes = JPEG_MAGIC + b"\xe0\x00\x10JFIF..."
    res = check_file("scan.jpg", valid_jpg_bytes, MAX_20MB)
    assert res.ok
    assert res.ext == "jpg"
    assert res.mime_type == "image/jpeg"
    assert res.reason is None

    res_jpeg = check_file("scan.jpeg", valid_jpg_bytes, MAX_20MB)
    assert res_jpeg.ok
    assert res_jpeg.ext == "jpeg"
    assert res_jpeg.mime_type == "image/jpeg"
