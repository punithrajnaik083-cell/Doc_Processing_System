"""Unit tests for PDF reading and OCR extraction."""
import io
from unittest.mock import patch
import pytest
from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from app.pipeline.reader import ReadError, read_document


def create_digital_pdf(lines: list[str]) -> bytes:
    """Generate a digital PDF with embedded text layer using reportlab."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    y = 700
    for line in lines:
        c.drawString(72, y, line)
        y -= 25
    c.save()
    return buf.getvalue()


def create_image_with_text(lines: list[str]) -> bytes:
    """Generate a PNG image containing printed lines of text."""
    img = Image.new("RGB", (1200, 600), color="white")
    draw = ImageDraw.Draw(img)
    y = 60
    for line in lines:
        draw.text((60, y), line, fill="black")
        y += 60
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def create_blank_image() -> bytes:
    """Generate a completely blank white image."""
    img = Image.new("RGB", (800, 600), color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_read_digital_pdf():
    """Verify that a digital PDF is read via text layer without running OCR."""
    pdf_bytes = create_digital_pdf([
        "SHREE GANESH TRADERS",
        "TAX INVOICE",
        "Invoice No: SGT/26-27/0418",
        "Date: 28/10/2026",
        "Total Amount: Rs 10,395.00"
    ])

    result = read_document(pdf_bytes, "pdf", max_pages=10)
    assert result.method == "pdf_text"
    assert result.confidence == 100.0
    assert result.page_count == 1
    assert "SHREE GANESH TRADERS" in result.text
    assert "SGT/26-27/0418" in result.text
    assert len(result.page_images) >= 1


def test_read_image_ocr():
    """Verify reading an image file using OCR."""
    fake_ocr_dict = {
        "text": ["SHREE", "GANESH", "TRADERS", "INVOICE", "NO", "0418", "TOTAL", "10395"],
        "conf": [95.0, 96.0, 92.0, 90.0, 89.0, 94.0, 91.0, 93.0],
        "block_num": [1, 1, 1, 1, 1, 1, 1, 1],
        "par_num": [1, 1, 1, 1, 1, 1, 1, 1],
        "line_num": [1, 1, 1, 1, 2, 2, 2, 2],
    }

    with patch("pytesseract.image_to_data", return_value=fake_ocr_dict):
        img_bytes = create_image_with_text(["SHREE GANESH TRADERS", "INVOICE NO 0418 TOTAL 10395"])
        result = read_document(img_bytes, "png", max_pages=10)

        assert result.method == "ocr"
        assert result.confidence is not None and result.confidence > 90.0
        assert "SHREE GANESH TRADERS" in result.text
        assert "0418" in result.text
        assert len(result.page_images) == 1


def test_blank_image_fails_with_error():
    """Verify that a blank image raises ReadError with exact expected message."""
    blank_ocr_dict = {
        "text": ["", "  "],
        "conf": [-1.0, -1.0],
        "block_num": [1, 1],
        "par_num": [1, 1],
        "line_num": [1, 1],
    }

    with patch("pytesseract.image_to_data", return_value=blank_ocr_dict):
        blank_bytes = create_blank_image()
        with pytest.raises(ReadError) as exc_info:
            read_document(blank_bytes, "png", max_pages=10)

        assert "No readable text found. The page may be blank, too blurry, or handwritten." in str(exc_info.value)


def test_scanned_pdf_falls_back_to_ocr():
    """Verify that a PDF without embedded text layer triggers scanned PDF OCR."""
    # Create empty PDF page with no text
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    c.showPage()
    c.save()
    empty_pdf_bytes = buf.getvalue()

    fake_ocr_dict = {
        "text": ["MANGALA", "MEDICALS", "INVOICE", "NO", "MM-5521", "TOTAL", "672"],
        "conf": [92.0, 90.0, 94.0, 88.0, 91.0, 95.0, 93.0],
        "block_num": [1, 1, 1, 1, 1, 1, 1],
        "par_num": [1, 1, 1, 1, 1, 1, 1],
        "line_num": [1, 1, 1, 1, 2, 2, 2],
    }

    with patch("pytesseract.image_to_data", return_value=fake_ocr_dict):
        result = read_document(empty_pdf_bytes, "pdf", max_pages=10)
        assert result.method == "ocr_scanned_pdf"
        assert "MANGALA MEDICALS" in result.text
        assert result.confidence is not None and result.confidence > 90.0

def test_pdf_exceeding_page_limit_rejected():
    """Verify PDFs exceeding the page limit are rejected."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)

    for _ in range(11):
        c.showPage()

    c.save()
    pdf_bytes = buf.getvalue()

    with pytest.raises(ReadError, match="This PDF has 11 pages. The limit is 10 pages."):
        read_document(pdf_bytes, "pdf", max_pages=10)
