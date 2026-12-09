"""Intake validation: pure checks on file size, extension, emptiness, and magic bytes."""
from dataclasses import dataclass
from typing import Optional

@dataclass
class IntakeResult:
    ok: bool
    ext: str
    mime_type: Optional[str] = None
    reason: Optional[str] = None

ALLOWED_EXTENSIONS = {"pdf", "jpg", "jpeg", "png"}

MIME_TYPES = {
    "pdf": "application/pdf",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
}

PDF_MAGIC = b"%PDF-"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xff\xd8\xff"

def check_file(filename: str, data: bytes, max_bytes: int) -> IntakeResult:
    """
    Validates a file according to intake rules in order:
    1. Empty file
    2. Extension in allowed set (pdf, jpg, jpeg, png)
    3. Size within max_bytes limit
    4. Magic bytes match extension
    """
    # 1. Empty file check
    if not data or len(data) == 0:
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        return IntakeResult(ok=False, ext=ext, reason="The file is empty.")

    # 2. Extension check
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        return IntakeResult(
            ok=False,
            ext=ext,
            reason=f"Unsupported file type (.{ext}). Upload a PDF, JPG or PNG."
        )

    # 3. File size check
    if len(data) > max_bytes:
        size_mb = len(data) / (1024 * 1024)
        limit_mb = max_bytes / (1024 * 1024)
        return IntakeResult(
            ok=False,
            ext=ext,
            reason=f"File is {size_mb:.1f} MB. The limit is {limit_mb:.0f} MB."
        )

    # 4. Magic bytes check
    is_valid_magic = False
    if ext == "pdf":
        is_valid_magic = data.startswith(PDF_MAGIC)
    elif ext == "png":
        is_valid_magic = data.startswith(PNG_MAGIC)
    elif ext in ("jpg", "jpeg"):
        is_valid_magic = data.startswith(JPEG_MAGIC)

    if not is_valid_magic:
        return IntakeResult(
            ok=False,
            ext=ext,
            reason=f"The file's content doesn't match its .{ext} extension. It may be renamed or damaged."
        )

    return IntakeResult(
        ok=True,
        ext=ext,
        mime_type=MIME_TYPES.get(ext),
        reason=None
    )
