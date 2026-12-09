"""Document reader module for digital PDFs and OCR of scanned PDFs/images."""
import io
import re
import time
from dataclasses import dataclass
from typing import Literal, Optional

from PIL import Image, ImageOps
import pypdfium2 as pdfium
import pytesseract

from app.config import settings

ReadMethod = Literal["pdf_text", "ocr", "ocr_scanned_pdf"]

PROCESSING_TIMEOUT_MESSAGE = (
    "Processing took too long. Try a smaller or clearer file."
)


class ProcessingTimeoutError(Exception):
    """Raised when the overall document processing deadline expires."""


def _check_deadline(deadline: Optional[float]) -> None:
    if deadline is not None and time.monotonic() >= deadline:
        raise ProcessingTimeoutError(PROCESSING_TIMEOUT_MESSAGE)


class ReadError(Exception):
    """Raised when reading a document fails or text cannot be extracted."""
    pass


@dataclass
class ReadResult:
    text: str
    method: ReadMethod
    confidence: Optional[float]
    page_count: int
    pages_processed: int
    page_images: list[Image.Image]


def _setup_tesseract():
    """Configure tesseract command path if specified."""
    if settings.TESSERACT_CMD:
        pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD


def _preprocess_image_for_ocr(img: Image.Image) -> Image.Image:
    """
    Preprocess image for optimal OCR:
    - Grayscale
    - Upscale if longest side < 1600 px to ~2000 px
    - Downscale if longest side > 4000 px to 4000 px
    - Autocontrast
    """
    gray = img.convert("L")
    w, h = gray.size
    longest = max(w, h)

    if longest < 1600:
        scale = 2000.0 / longest
        gray = gray.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)
    elif longest > 4000:
        scale = 4000.0 / longest
        gray = gray.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)

    return ImageOps.autocontrast(gray)


def _ocr_image(
    img: Image.Image,
    deadline: Optional[float] = None,
) -> tuple[str, float]:
    """
    Run Tesseract OCR on an image and rebuild structured line-by-line text.
    Returns (rebuilt_text, mean_confidence).
    """
    _check_deadline(deadline)
    _setup_tesseract()
    preprocessed = _preprocess_image_for_ocr(img)
    _check_deadline(deadline)

    timeout_seconds = 60
    if deadline is not None:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ProcessingTimeoutError(PROCESSING_TIMEOUT_MESSAGE)
        timeout_seconds = max(1, min(60, int(remaining)))

    try:
        data = pytesseract.image_to_data(
            preprocessed,
            lang="eng",
            config="--oem 1 --psm 6",
            output_type=pytesseract.Output.DICT,
            timeout=timeout_seconds,
        )
    except pytesseract.TesseractNotFoundError as e:
        raise ReadError(
            "Tesseract OCR is not installed or not found on system PATH. "
            "Set TESSERACT_CMD in backend/.env."
        ) from e
    except Exception as e:
        _check_deadline(deadline)
        raise ReadError(f"OCR execution failed: {str(e)}") from e

    _check_deadline(deadline)

    # Rebuild line by line using block_num, par_num, line_num
    lines_dict: dict[tuple[int, int, int], list[str]] = {}
    confidences: list[float] = []

    n_boxes = len(data.get("text", []))
    for i in range(n_boxes):
        word = data["text"][i].strip()
        conf = float(data["conf"][i])

        if conf >= 0:
            confidences.append(conf)

        if not word:
            continue

        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        if key not in lines_dict:
            lines_dict[key] = []
        lines_dict[key].append(word)

    rebuilt_lines = [" ".join(words) for words in lines_dict.values()]
    text = "\n".join(rebuilt_lines).strip()

    mean_conf = (sum(confidences) / len(confidences)) if confidences else 0.0
    return text, round(mean_conf, 2)

def read_document(
    data: bytes,
    ext: str,
    max_pages: int,
    deadline: Optional[float] = None,
) -> ReadResult:
    """
    Reads a document (PDF or image).
    - Digital PDF: extracts embedded text layer.
    - Scanned PDF: renders pages and runs OCR.
    - Images: preprocesses and runs OCR.
    """
    clean_ext = ext.lower().strip().lstrip(".")

    if clean_ext == "pdf":
        try:
            pdf = pdfium.PdfDocument(data)
        except pdfium.PdfiumError as e:
            err_msg = str(e).lower()
            if "password" in err_msg or "encrypted" in err_msg:
                raise ReadError("This PDF is password-protected. Remove the password and upload it again.")
            raise ReadError("This PDF is damaged or not a real PDF.")
        except Exception as e:
            raise ReadError("This PDF is damaged or not a real PDF.")

        page_count = len(pdf)
        if page_count == 0:
            raise ReadError("This PDF is damaged or not a real PDF.")

        if page_count > max_pages:
            raise ReadError(
                f"This PDF has {page_count} pages. The limit is {max_pages} pages."
            )

        pages_to_process = page_count
        pages_to_process = min(page_count, max_pages)
        page_images: list[Image.Image] = []

        # Always render up to the first 3 pages at 150 DPI for preview / AI
        for i in range(min(page_count, 3)):
            _check_deadline(deadline)
            try:
                page = pdf[i]
                pil_img = page.render(scale=150.0 / 72.0).to_pil()
                if pil_img.mode != "RGB":
                    pil_img = pil_img.convert("RGB")
                page_images.append(pil_img)
            except Exception:
                pass

        # 1. Try embedded text extraction
        extracted_pages_text: list[str] = []
        for i in range(pages_to_process):
            _check_deadline(deadline)
            page = pdf[i]
            textpage = page.get_textpage()
            page_text = textpage.get_text_range() or ""
            extracted_pages_text.append(page_text.strip())

        full_extracted_text = "\n\n".join(t for t in extracted_pages_text if t).strip()
        non_ws_count = len(re.sub(r"\s", "", full_extracted_text))

        if non_ws_count >= 40:
            return ReadResult(
                text=full_extracted_text,
                method="pdf_text",
                confidence=100.0,
                page_count=page_count,
                pages_processed=pages_to_process,
                page_images=page_images,
            )

        # 2. Scanned PDF fallback: render each page at 300 DPI and run OCR
        ocr_texts: list[str] = []
        page_confs: list[float] = []

        for i in range(pages_to_process):
            _check_deadline(deadline)
            page = pdf[i]
            # 300 DPI
            high_res_img = page.render(scale=300.0 / 72.0).to_pil()
            page_txt, page_conf = _ocr_image(high_res_img, deadline)
            if page_txt:
                ocr_texts.append(page_txt)
            page_confs.append(page_conf)

        final_ocr_text = "\n\n".join(ocr_texts).strip()
        final_non_ws = len(re.sub(r"\s", "", final_ocr_text))

        if final_non_ws < 25:
            raise ReadError("No readable text found. The page may be blank, too blurry, or handwritten.")

        avg_conf = (sum(page_confs) / len(page_confs)) if page_confs else 0.0

        return ReadResult(
            text=final_ocr_text,
            method="ocr_scanned_pdf",
            confidence=round(avg_conf, 2),
            page_count=page_count,
            pages_processed=pages_to_process,
            page_images=page_images,
        )

    elif clean_ext in ("jpg", "jpeg", "png"):
        _check_deadline(deadline)
        try:
            raw_img = Image.open(io.BytesIO(data))
            img = ImageOps.exif_transpose(raw_img)
            if img.mode != "RGB":
                img = img.convert("RGB")
        except Exception:
            raise ReadError("This image file is damaged or unreadable.")

        page_images = [img]
        ocr_text, ocr_conf = _ocr_image(img, deadline)

        final_non_ws = len(re.sub(r"\s", "", ocr_text))
        if final_non_ws < 25:
            raise ReadError("No readable text found. The page may be blank, too blurry, or handwritten.")

        return ReadResult(
            text=ocr_text,
            method="ocr",
            confidence=round(ocr_conf, 2),
            page_count=1,
            pages_processed=1,
            page_images=page_images,
        )

    else:
        raise ReadError(f"Unsupported file format for reader: .{clean_ext}")
