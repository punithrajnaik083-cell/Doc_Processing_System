"""AI extraction module using Claude structured outputs."""
import base64
import io
import time
from dataclasses import dataclass
from typing import Any, Literal, Optional

import anthropic
from PIL import Image
from pydantic import BaseModel
from app.config import settings
from app.pipeline.reader import ProcessingTimeoutError


DocType = Literal[
    "Tax Invoice",
    "Invoice",
    "Receipt",
    "Purchase Order",
    "Credit Note",
    "Debit Note",
    "Quotation",
    "Bank Statement",
    "Delivery Challan",
    "Shipping Document",
    "Unknown",
]



class BankTransaction(BaseModel):
    transaction_date: Optional[str] = None  # Preserve printed date for validation
    description: Optional[str] = None
    debit: Optional[float] = None
    credit: Optional[float] = None
    balance: Optional[float] = None
    reference: Optional[str] = None


class AiExtraction(BaseModel):
    document_type: DocType

    # Invoice and business document fields
    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None
    vendor_name: Optional[str] = None
    vendor_gstin: Optional[str] = None
    buyer_name: Optional[str] = None
    buyer_gstin: Optional[str] = None
    place_of_supply: Optional[str] = None
    subtotal: Optional[float] = None
    cgst: Optional[float] = None
    sgst: Optional[float] = None
    igst: Optional[float] = None
    round_off: Optional[float] = None
    total_amount: Optional[float] = None
    currency: Optional[str] = None
    tracking_number: Optional[str] = None
    transporter: Optional[str] = None

    # Bank statement fields
    account_holder: Optional[str] = None
    account_number: Optional[str] = None
    statement_period_start: Optional[str] = None
    statement_period_end: Optional[str] = None
    opening_balance: Optional[float] = None
    closing_balance: Optional[float] = None
    transactions: Optional[list[BankTransaction]] = None

    notes: str = ""



@dataclass
class AiResult:
    data: AiExtraction
    input_tokens: int
    output_tokens: int
    model: str


class AiUnavailable(Exception):
    """Raised when the AI extraction fails or is unavailable."""
    pass


PROMPT_TEMPLATE = """You are extracting data from one Indian business document for an accounts team. You are given images of up to the first three pages and the OCR text of the document. The OCR text can contain recognition errors; when the image and the OCR text disagree, trust the image.

A rule-based pre-check guessed the document type as: {RULES_TYPE_GUESS}.

Fill in the output fields:
- document_type: one of Tax Invoice, Invoice, Receipt, Purchase Order, Credit Note, Debit Note, Quotation, Bank Statement, Delivery Challan, or Unknown if this is not a business document (for example personal notes, a photo, a letter).
- Copy values exactly as printed. Never guess or invent a value; use null when it is not on the document.
- invoice_number: the document's own number (invoice, bill, receipt or note number), not a PO number, order ID or GSTIN.
- invoice_date: the issue date as YYYY-MM-DD. Dates printed like 05/11/2026 are day-first (Indian format): 5 November 2026.
- vendor_name and vendor_gstin: the seller or issuer of the document, usually at the top. buyer_name and buyer_gstin: the "Bill To", "Buyer" or "Customer" party.
- place_of_supply: the state printed as place of supply, if any.
- tracking_number: the shipment tracking number, AWB number, or tracking ID, if present. Do not use the Bill of Lading number as the tracking number unless explicitly identified as the tracking number.
- transporter: the shipping carrier, logistics company, or transporter name, if present.
- subtotal: the taxable value before GST. cgst, sgst (also UTGST) and igst: tax amounts in rupees, not percentages. round_off: may be negative. total_amount: the final amount payable.
- Amounts are plain numbers: no commas, no currency symbols. A rupee sign misread as "2", "7" or "%" at the start of an amount is a common OCR error; check the image.
- currency: ISO code, INR unless the document clearly shows another currency.

BANK STATEMENT EXTRACTION RULES (apply when document_type is Bank Statement):
- account_holder: account holder's name exactly as printed.
- account_number: account number exactly as printed. Do not confuse it with customer IDs or reference numbers.
- statement_period_start and statement_period_end: statement period boundaries, preserving the printed date format.
- opening_balance: opening balance at the beginning of the statement.
- closing_balance: closing balance at the end of the statement.
- transactions: extract each visible transaction as a separate entry:
  - transaction_date: preserve the exact printed date; do not correct invalid dates.
  - description: transaction narration or description.
  - debit: money withdrawn or debited. Use null if absent.
  - credit: money deposited or credited. Use null if absent.
  - balance: running balance after the transaction, if printed.
  - reference: cheque number, UTR, or transaction reference, if printed.
- Amounts must be numeric, without currency symbols or commas.
- Do not invent missing transactions, dates, amounts, or balances.
- Do not treat opening or closing balances as transactions.
- Preserve transaction order as printed.
- If a transaction row is unclear, leave uncertain fields null rather than guessing.
- For all other document types, leave bank statement fields null.

- notes: an empty string, or one short sentence about anything that looks wrong or suspicious (for example a total that doesn't add up, an altered number, a tax invoice without a GSTIN).

OCR TEXT:
\"\"\"
{OCR_TEXT}
\"\"\""""


def _prepare_image_block(img: Image.Image) -> dict[str, Any]:
    """Resizes image so longest side is at most 1568 px and returns base64 JPEG block."""
    w, h = img.size
    longest = max(w, h)
    target = img
    if longest > 1568:
        scale = 1568.0 / longest
        target = img.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)

    if target.mode != "RGB":
        target = target.convert("RGB")

    buf = io.BytesIO()
    target.save(buf, format="JPEG", quality=85)
    b64_data = base64.b64encode(buf.getvalue()).decode("utf-8")

    return {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": "image/jpeg",
            "data": b64_data,
        },
    }


def extract_with_ai(
    text: str,
    images: list[Image.Image],
    rules_type_guess: str,
    deadline: Optional[float] = None,
) -> AiResult:
    """Extract fields using Claude structured outputs."""
    if not settings.ANTHROPIC_API_KEY:
        raise AiUnavailable("missing_api_key")

    try:
        if deadline is not None:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ProcessingTimeoutError(
                    "Processing took too long. Try a smaller or clearer file."
                )
            timeout_seconds = min(60.0, remaining)
        else:
            timeout_seconds = 60.0

        client = anthropic.Anthropic(
            api_key=settings.ANTHROPIC_API_KEY,
            max_retries=0,
            timeout=timeout_seconds,
        )

        image_blocks = [_prepare_image_block(img) for img in images[:3]]

        if deadline is not None:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ProcessingTimeoutError(
                    "Processing took too long. Try a smaller or clearer file."
                )
            client = anthropic.Anthropic(
                api_key=settings.ANTHROPIC_API_KEY,
                max_retries=0,
                timeout=min(60.0, remaining),
            )

        text_prompt = PROMPT_TEMPLATE.format(
            RULES_TYPE_GUESS=rules_type_guess or "Unknown",
            OCR_TEXT=(text or "")[:15000],
        )

        messages = [
            {
                "role": "user",
                "content": image_blocks + [{"type": "text", "text": text_prompt}],
            }
        ]

        response = client.messages.parse(
            model=settings.CLAUDE_MODEL,
            max_tokens=4096,
            messages=messages,
            output_format=AiExtraction,
        )

        if deadline is not None and time.monotonic() >= deadline:
            raise ProcessingTimeoutError(
                "Processing took too long. Try a smaller or clearer file."
            )

        if response.stop_reason == "refusal":
            raise AiUnavailable("refused")

        input_tokens = response.usage.input_tokens if response.usage else 0
        output_tokens = response.usage.output_tokens if response.usage else 0

        return AiResult(
            data=response.parsed_output,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            model=settings.CLAUDE_MODEL,
        )

    except ProcessingTimeoutError:
        raise
    except AiUnavailable:
        raise
    except anthropic.APIError as e:
        raise AiUnavailable(type(e).__name__) from e
    except Exception as e:
        raise AiUnavailable(type(e).__name__) from e