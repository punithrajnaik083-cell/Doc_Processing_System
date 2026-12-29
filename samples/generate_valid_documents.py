"""Generate 9 valid sample PDF documents for QlamAI covering all supported document types."""
from __future__ import annotations

import sys
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import Table, TableStyle

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.pipeline.gstin import check_char  # noqa: E402

OUT_DIR = Path(__file__).resolve().parent / "valid_documents"
OUT_DIR.mkdir(parents=True, exist_ok=True)

PAGE_W, PAGE_H = A4
MARGIN = 18 * mm
CONTENT_W = PAGE_W - 2 * MARGIN

PRIMARY = colors.HexColor("#1E293B")
ACCENT = colors.HexColor("#0F766E")
MUTED = colors.HexColor("#475569")
BORDER = colors.HexColor("#CBD5E1")
BG_LIGHT = colors.HexColor("#F8FAFC")


def make_gstin(state_code: str, pan: str, entity: str = "1") -> str:
    """Build a 15-character GSTIN with a valid checksum."""
    first14 = f"{state_code}{pan}{entity}Z"
    return first14 + check_char(first14)


BUYER_NAME = "QlamAI Solutions Pvt. Ltd."
BUYER_ADDRESS = "4th Floor, Prestige Tech Park, Outer Ring Road, Bengaluru, Karnataka - 560103"
BUYER_GSTIN = make_gstin("29", "AABCQ4321K", "1")


def draw_header(
    c: canvas.Canvas,
    doc_title: str,
    vendor_name: str,
    vendor_lines: list[str],
    meta_rows: list[tuple[str, str]],
) -> float:
    """Draw a clean business document header and return the next y position."""
    y = PAGE_H - MARGIN

    # Document title bar
    c.setFillColor(PRIMARY)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(MARGIN, y, doc_title)

    c.setFillColor(ACCENT)
    c.setFont("Helvetica-Bold", 10)
    c.drawRightString(PAGE_W - MARGIN, y + 2, "ORIGINAL FOR RECIPIENT")

    y -= 6 * mm
    c.setStrokeColor(ACCENT)
    c.setLineWidth(1.5)
    c.line(MARGIN, y, PAGE_W - MARGIN, y)
    y -= 8 * mm

    # Left: Vendor details
    left_y = y
    c.setFillColor(PRIMARY)
    c.setFont("Helvetica-Bold", 12)
    c.drawString(MARGIN, left_y, vendor_name)
    left_y -= 5 * mm

    c.setFillColor(MUTED)
    c.setFont("Helvetica", 9.5)
    for line in vendor_lines:
        c.drawString(MARGIN, left_y, line)
        left_y -= 4.5 * mm

    # Right: Metadata box
    right_y = y
    label_x = PAGE_W - MARGIN - 75 * mm
    val_x = PAGE_W - MARGIN
    for label, val in meta_rows:
        c.setFillColor(MUTED)
        c.setFont("Helvetica-Bold", 9.5)
        c.drawString(label_x, right_y, label)
        c.setFillColor(PRIMARY)
        c.setFont("Helvetica", 9.5)
        c.drawRightString(val_x, right_y, val)
        right_y -= 5 * mm

    return min(left_y, right_y) - 6 * mm


def draw_party_box(
    c: canvas.Canvas,
    y: float,
    heading: str,
    party_name: str,
    party_lines: list[str],
) -> float:
    """Draw a Bill To / Ship To / Customer box and return next y."""
    box_h = (10 + len(party_lines) * 4.5 + 4) * mm
    c.setFillColor(BG_LIGHT)
    c.setStrokeColor(BORDER)
    c.setLineWidth(0.75)
    c.roundRect(MARGIN, y - box_h, CONTENT_W, box_h, 3, fill=1, stroke=1)

    ty = y - 5.5 * mm
    c.setFillColor(ACCENT)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(MARGIN + 4 * mm, ty, heading)
    ty -= 5 * mm

    c.setFillColor(PRIMARY)
    c.setFont("Helvetica-Bold", 10.5)
    c.drawString(MARGIN + 4 * mm, ty, party_name)
    ty -= 4.5 * mm

    c.setFillColor(MUTED)
    c.setFont("Helvetica", 9.5)
    for line in party_lines:
        c.drawString(MARGIN + 4 * mm, ty, line)
        ty -= 4.5 * mm

    return y - box_h - 7 * mm


def draw_table(
    c: canvas.Canvas,
    y: float,
    data: list[list[str]],
    col_widths: list[float],
    right_align_cols: set[int] | None = None,
) -> float:
    """Render a styled Platypus Table at y and return the next y position."""
    right_align_cols = right_align_cols or set()
    table = Table(data, colWidths=col_widths)
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 9),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
        ("TOPPADDING", (0, 0), (-1, 0), 6),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 5),
        ("TOPPADDING", (0, 1), (-1, -1), 5),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]
    for col_idx in right_align_cols:
        style_cmds.append(("ALIGN", (col_idx, 0), (col_idx, -1), "RIGHT"))

    table.setStyle(TableStyle(style_cmds))
    _, h = table.wrapOn(c, CONTENT_W, PAGE_H)
    table.drawOn(c, MARGIN, y - h)
    return y - h - 7 * mm


def draw_totals_block(
    c: canvas.Canvas,
    y: float,
    rows: list[tuple[str, str, bool]],
) -> float:
    """Draw right-aligned totals summary and return next y."""
    label_x = PAGE_W - MARGIN - 68 * mm
    val_x = PAGE_W - MARGIN

    for label, val, is_bold in rows:
        if is_bold:
            c.setStrokeColor(PRIMARY)
            c.setLineWidth(1)
            c.line(label_x, y + 3.5 * mm, val_x, y + 3.5 * mm)
            c.setFont("Helvetica-Bold", 11)
            c.setFillColor(PRIMARY)
        else:
            c.setFont("Helvetica", 9.5)
            c.setFillColor(MUTED)
        c.drawString(label_x, y, label)
        c.setFillColor(PRIMARY)
        c.drawRightString(val_x, y, val)
        y -= 6 * mm

    return y


def draw_footer(c: canvas.Canvas, signatory_name: str, notes: list[str] | None = None) -> None:
    """Draw footer notes and authorized signatory."""
    y = 38 * mm
    if notes:
        c.setFillColor(MUTED)
        c.setFont("Helvetica-Bold", 8.5)
        c.drawString(MARGIN, y, "Terms & Notes:")
        c.setFont("Helvetica", 8.5)
        ny = y - 4 * mm
        for note in notes:
            c.drawString(MARGIN, ny, f"- {note}")
            ny -= 3.8 * mm

    c.setFillColor(PRIMARY)
    c.setFont("Helvetica-Bold", 9.5)
    c.drawRightString(PAGE_W - MARGIN, 36 * mm, f"For {signatory_name}")
    c.setFont("Helvetica", 8.5)
    c.setFillColor(MUTED)
    c.drawRightString(PAGE_W - MARGIN, 22 * mm, "Authorized Signatory")


# ---------------------------------------------------------------------------
# 1. Tax Invoice
# ---------------------------------------------------------------------------
def generate_tax_invoice() -> Path:
    path = OUT_DIR / "01_tax_invoice.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    vendor = "Kaveri Tech Systems Pvt. Ltd."
    v_gstin = make_gstin("29", "AAACK5678M", "1")

    y = draw_header(
        c,
        "TAX INVOICE",
        vendor,
        [
            "No. 42, 100 Feet Road, Indiranagar, Bengaluru, Karnataka - 560038",
            f"GSTIN: {v_gstin}",
            "Email: billing@kaveritech.in | Phone: +91 80 4123 7890",
        ],
        [
            ("Invoice No:", "KTS-2026-0142"),
            ("Invoice Date:", "18-12-2026"),
            ("Place of Supply:", "Karnataka (29)"),
            ("Payment Terms:", "Net 30 Days"),
        ],
    )

    y = draw_party_box(
        c,
        y,
        "BILL TO",
        BUYER_NAME,
        [BUYER_ADDRESS, f"GSTIN: {BUYER_GSTIN}"],
    )

    table_data = [
        ["#", "Description", "HSN/SAC", "Qty", "Rate (INR)", "Amount (INR)"],
        ["1", "Enterprise Cloud Server Hosting", "998315", "2", "15,000.00", "30,000.00"],
        ["2", "Managed Kubernetes Support", "998313", "1", "12,000.00", "12,000.00"],
        ["3", "SSL & Security Audit Package", "998319", "1", "8,000.00", "8,000.00"],
    ]
    y = draw_table(
        c,
        y,
        table_data,
        [10 * mm, 68 * mm, 22 * mm, 14 * mm, 28 * mm, 32 * mm],
        {3, 4, 5},
    )

    y = draw_totals_block(
        c,
        y,
        [
            ("Subtotal:", "Rs. 50,000.00", False),
            ("CGST (9%):", "Rs. 4,500.00", False),
            ("SGST (9%):", "Rs. 4,500.00", False),
            ("Grand Total:", "Rs. 59,000.00", True),
        ],
    )

    draw_footer(
        c,
        vendor,
        [
            "Subject to Bengaluru jurisdiction.",
            "Please quote Invoice No. KTS-2026-0142 on all remittance advices.",
        ],
    )
    c.save()
    return path


# ---------------------------------------------------------------------------
# 2. Invoice (Non-Tax / Commercial Invoice)
# ---------------------------------------------------------------------------
def generate_invoice() -> Path:
    path = OUT_DIR / "02_invoice.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    vendor = "Deccan Office Solutions"
    v_gstin = make_gstin("29", "AABCD8821R", "1")

    y = draw_header(
        c,
        "INVOICE",
        vendor,
        [
            "18 MG Road, Shivajinagar, Bengaluru, Karnataka - 560001",
            f"GSTIN: {v_gstin}",
            "Email: accounts@deccanoffice.in | Phone: +91 80 2558 4411",
        ],
        [
            ("Invoice No:", "DOS-2026-089"),
            ("Invoice Date:", "19-12-2026"),
            ("Place of Supply:", "Karnataka (29)"),
            ("Due Date:", "02-01-2027"),
        ],
    )

    y = draw_party_box(
        c,
        y,
        "BILL TO",
        BUYER_NAME,
        [BUYER_ADDRESS, f"GSTIN: {BUYER_GSTIN}"],
    )

    table_data = [
        ["#", "Description", "HSN", "Qty", "Rate (INR)", "Amount (INR)"],
        ["1", "Ergonomic Mesh Office Chairs", "9401", "4", "6,500.00", "26,000.00"],
        ["2", "Modular Conference Table", "9403", "1", "14,000.00", "14,000.00"],
    ]
    y = draw_table(
        c,
        y,
        table_data,
        [10 * mm, 72 * mm, 18 * mm, 14 * mm, 28 * mm, 32 * mm],
        {3, 4, 5},
    )

    y = draw_totals_block(
        c,
        y,
        [
            ("Subtotal:", "Rs. 40,000.00", False),
            ("CGST (9%):", "Rs. 3,600.00", False),
            ("SGST (9%):", "Rs. 3,600.00", False),
            ("Total Amount:", "Rs. 47,200.00", True),
        ],
    )

    draw_footer(
        c,
        vendor,
        ["Goods once sold will not be taken back without prior approval."],
    )
    c.save()
    return path


# ---------------------------------------------------------------------------
# 3. Credit Note
# ---------------------------------------------------------------------------
def generate_credit_note() -> Path:
    path = OUT_DIR / "03_credit_note.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    vendor = "Malabar Electronics Pvt. Ltd."
    v_gstin = make_gstin("32", "AABCM1122E", "1")

    y = draw_header(
        c,
        "CREDIT NOTE",
        vendor,
        [
            "2nd Floor, MG Road, Ernakulam, Kochi, Kerala - 682016",
            f"GSTIN: {v_gstin}",
            "Email: returns@malabarelec.in",
        ],
        [
            ("Credit Note No:", "CN-2026-0041"),
            ("Document Date:", "20-12-2026"),
            ("Original Invoice:", "ME-2026-0912"),
            ("Reason:", "Damaged Goods Return"),
        ],
    )

    y = draw_party_box(
        c,
        y,
        "ISSUED TO",
        BUYER_NAME,
        [BUYER_ADDRESS, f"GSTIN: {BUYER_GSTIN}"],
    )

    table_data = [
        ["#", "Returned Item Description", "HSN", "Qty", "Rate (INR)", "Credit (INR)"],
        ["1", "27-inch 4K IPS Monitor (Damaged Bezel)", "8528", "1", "18,000.00", "18,000.00"],
        ["2", "USB-C Docking Station", "8471", "1", "4,000.00", "4,000.00"],
    ]
    y = draw_table(
        c,
        y,
        table_data,
        [10 * mm, 72 * mm, 18 * mm, 14 * mm, 28 * mm, 32 * mm],
        {3, 4, 5},
    )

    y = draw_totals_block(
        c,
        y,
        [
            ("Subtotal:", "Rs. 22,000.00", False),
            ("IGST (18%):", "Rs. 3,960.00", False),
            ("Total Credit:", "Rs. 25,960.00", True),
        ],
    )

    draw_footer(
        c,
        vendor,
        ["Credit amount adjusted against future invoices or refunded within 7 working days."],
    )
    c.save()
    return path


# ---------------------------------------------------------------------------
# 4. Debit Note
# ---------------------------------------------------------------------------
def generate_debit_note() -> Path:
    path = OUT_DIR / "04_debit_note.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    vendor = "Western Logistics & Packaging LLP"
    v_gstin = make_gstin("27", "AABFW7744L", "1")

    y = draw_header(
        c,
        "DEBIT NOTE",
        vendor,
        [
            "Plot 14, MIDC Industrial Area, Andheri East, Mumbai, Maharashtra - 400093",
            f"GSTIN: {v_gstin}",
            "Email: billing@westernlogistics.in",
        ],
        [
            ("Debit Note No:", "DN-2026-0019"),
            ("Document Date:", "21-12-2026"),
            ("Reference Inv:", "WLP-2026-304"),
            ("Reason:", "Additional Freight Charge"),
        ],
    )

    y = draw_party_box(
        c,
        y,
        "BILLED TO",
        BUYER_NAME,
        [BUYER_ADDRESS, f"GSTIN: {BUYER_GSTIN}"],
    )

    table_data = [
        ["#", "Particulars", "SAC", "Qty", "Rate (INR)", "Amount (INR)"],
        ["1", "Express Air Freight Surcharge", "9965", "1", "6,500.00", "6,500.00"],
        ["2", "Special Wooden Crating & Handling", "9985", "1", "3,500.00", "3,500.00"],
    ]
    y = draw_table(
        c,
        y,
        table_data,
        [10 * mm, 72 * mm, 18 * mm, 14 * mm, 28 * mm, 32 * mm],
        {3, 4, 5},
    )

    y = draw_totals_block(
        c,
        y,
        [
            ("Subtotal:", "Rs. 10,000.00", False),
            ("IGST (18%):", "Rs. 1,800.00", False),
            ("Total Debit:", "Rs. 11,800.00", True),
        ],
    )

    draw_footer(
        c,
        vendor,
        ["Please remit the additional debit amount within 15 days."],
    )
    c.save()
    return path


# ---------------------------------------------------------------------------
# 5. Receipt
# ---------------------------------------------------------------------------
def generate_receipt() -> Path:
    path = OUT_DIR / "05_receipt.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    vendor = "Nandi Hospitality & Catering Services"

    y = draw_header(
        c,
        "PAYMENT RECEIPT",
        vendor,
        [
            "75 Residency Road, Richmond Town, Bengaluru, Karnataka - 560025",
            "Phone: +91 80 2221 9900 | Email: desk@nandihospitality.in",
        ],
        [
            ("Receipt No:", "REC-2026-4412"),
            ("Receipt Date:", "22-12-2026"),
            ("Payment Mode:", "UPI / NEFT"),
            ("Transaction Ref:", "UTR63551298741"),
        ],
    )

    y = draw_party_box(
        c,
        y,
        "RECEIVED WITH THANKS FROM",
        BUYER_NAME,
        [BUYER_ADDRESS],
    )

    table_data = [
        ["#", "Payment Description", "Qty", "Rate (INR)", "Amount (INR)"],
        ["1", "Annual Team Offsite Catering & Lunch Buffet", "30", "750.00", "22,500.00"],
        ["2", "Conference Room Audio/Visual Setup", "1", "2,500.00", "2,500.00"],
    ]
    y = draw_table(
        c,
        y,
        table_data,
        [12 * mm, 88 * mm, 16 * mm, 28 * mm, 30 * mm],
        {2, 3, 4},
    )

    y = draw_totals_block(
        c,
        y,
        [
            ("Subtotal:", "Rs. 25,000.00", False),
            ("Total Paid:", "Rs. 25,000.00", True),
        ],
    )

    draw_footer(
        c,
        vendor,
        ["Payment received in full. Thank you for your business!"],
    )
    c.save()
    return path


# ---------------------------------------------------------------------------
# 6. Quotation
# ---------------------------------------------------------------------------
def generate_quotation() -> Path:
    path = OUT_DIR / "06_quotation.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    vendor = "Aravalli IT Infrastructure Pvt. Ltd."
    v_gstin = make_gstin("06", "AABCA9012D", "1")

    y = draw_header(
        c,
        "QUOTATION",
        vendor,
        [
            "Tower B, Cyber Hub, DLF Phase 2, Gurugram, Haryana - 122002",
            f"GSTIN: {v_gstin}",
            "Email: sales@aravalliit.in",
        ],
        [
            ("Quotation No:", "QTN-2026-0718"),
            ("Document Date:", "23-12-2026"),
            ("Valid Until:", "22-01-2027"),
            ("Delivery:", "7-10 Business Days"),
        ],
    )

    y = draw_party_box(
        c,
        y,
        "QUOTATION FOR",
        BUYER_NAME,
        [BUYER_ADDRESS, f"GSTIN: {BUYER_GSTIN}"],
    )

    table_data = [
        ["#", "Proposed Item / Service", "HSN", "Qty", "Unit Price (INR)", "Total (INR)"],
        ["1", "Enterprise Wi-Fi 6E Access Points", "8517", "5", "18,000.00", "90,000.00"],
        ["2", "24-Port PoE+ Managed Network Switch", "8517", "2", "35,000.00", "70,000.00"],
        ["3", "On-site Structured Cabling & Setup", "9987", "1", "20,000.00", "20,000.00"],
    ]
    y = draw_table(
        c,
        y,
        table_data,
        [10 * mm, 68 * mm, 18 * mm, 14 * mm, 32 * mm, 32 * mm],
        {3, 4, 5},
    )

    y = draw_totals_block(
        c,
        y,
        [
            ("Subtotal:", "Rs. 1,80,000.00", False),
            ("IGST (18%):", "Rs. 32,400.00", False),
            ("Grand Total:", "Rs. 2,12,400.00", True),
        ],
    )

    draw_footer(
        c,
        vendor,
        [
            "This quotation is valid for 30 days from the date of issue.",
            "50% advance with Purchase Order, 50% on installation sign-off.",
        ],
    )
    c.save()
    return path


# ---------------------------------------------------------------------------
# 7. Purchase Order
# ---------------------------------------------------------------------------
def generate_purchase_order() -> Path:
    path = OUT_DIR / "07_purchase_order.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    vendor = "Surya Paper & Packaging Mills"
    v_gstin = make_gstin("29", "AABCS3344P", "1")

    y = draw_header(
        c,
        "PURCHASE ORDER",
        BUYER_NAME,
        [
            BUYER_ADDRESS,
            f"GSTIN: {BUYER_GSTIN}",
            "Email: procurement@qlamai.in",
        ],
        [
            ("Purchase Order No:", "PO-2026-0305"),
            ("Document Date:", "24-12-2026"),
            ("Delivery Date:", "31-12-2026"),
            ("Payment Terms:", "Net 30 Days"),
        ],
    )

    y = draw_party_box(
        c,
        y,
        "VENDOR / SUPPLIER",
        vendor,
        [
            "Plot 88, Peenya Industrial Area, Bengaluru, Karnataka - 560058",
            f"GSTIN: {v_gstin}",
        ],
    )

    table_data = [
        ["#", "Item Description", "HSN", "Qty", "Rate (INR)", "Amount (INR)"],
        ["1", "A4 Copier Paper 80 GSM (500 Sheets/Ream)", "4802", "100", "260.00", "26,000.00"],
        ["2", "Corrugated Archive Storage Boxes", "4819", "50", "180.00", "9,000.00"],
    ]
    y = draw_table(
        c,
        y,
        table_data,
        [10 * mm, 72 * mm, 18 * mm, 14 * mm, 28 * mm, 32 * mm],
        {3, 4, 5},
    )

    y = draw_totals_block(
        c,
        y,
        [
            ("Subtotal:", "Rs. 35,000.00", False),
            ("CGST (9%):", "Rs. 3,150.00", False),
            ("SGST (9%):", "Rs. 3,150.00", False),
            ("Total Order Value:", "Rs. 41,300.00", True),
        ],
    )

    draw_footer(
        c,
        BUYER_NAME,
        [
            "Please mention PO-2026-0305 on your Delivery Challan and Tax Invoice.",
        ],
    )
    c.save()
    return path


# ---------------------------------------------------------------------------
# 8. Delivery Challan
# ---------------------------------------------------------------------------
def generate_delivery_challan() -> Path:
    path = OUT_DIR / "08_delivery_challan.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    vendor = "Vindhya Industrial Hardware Pvt. Ltd."
    v_gstin = make_gstin("29", "AABCV5511N", "1")

    y = draw_header(
        c,
        "DELIVERY CHALLAN",
        vendor,
        [
            "No. 19, Bommasandra Industrial Area, Bengaluru, Karnataka - 560099",
            f"GSTIN: {v_gstin}",
            "Email: dispatch@vindhyahardware.in",
        ],
        [
            ("Delivery Challan No:", "DC-2026-0114"),
            ("Document Date:", "26-12-2026"),
            ("Vehicle No:", "KA-01-MN-4821"),
            ("Transporter:", "SafeExpress Logistics"),
        ],
    )

    y = draw_party_box(
        c,
        y,
        "CONSIGNEE / SHIP TO",
        BUYER_NAME,
        [BUYER_ADDRESS, f"GSTIN: {BUYER_GSTIN}"],
    )

    table_data = [
        ["#", "Material Description", "HSN", "Unit", "Qty Dispatched", "Remarks"],
        ["1", "Server Rack 42U Enclosure", "8538", "Nos", "2", "Sealed & Intact"],
        ["2", "Heavy-Duty PDU Power Strips", "8536", "Nos", "6", "Packed in Box #2"],
        ["3", "Cat6A Patch Cords (2m)", "8544", "Pcs", "40", "Packed in Box #3"],
    ]
    y = draw_table(
        c,
        y,
        table_data,
        [10 * mm, 66 * mm, 18 * mm, 16 * mm, 28 * mm, 36 * mm],
        {4},
    )

    c.setFillColor(MUTED)
    c.setFont("Helvetica", 9.5)
    c.drawString(MARGIN, y, "Reason for Movement of Goods: Supply on Approval / Job Work Dispatch (Not for Sale)")

    draw_footer(
        c,
        vendor,
        [
            "Receiver Signature & Stamp required upon delivery.",
            "Goods dispatched in good condition.",
        ],
    )
    c.save()
    return path


# ---------------------------------------------------------------------------
# 9. Bank Statement
# ---------------------------------------------------------------------------
def generate_bank_statement() -> Path:
    path = OUT_DIR / "09_bank_statement.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)

    y = draw_header(
        c,
        "BANK STATEMENT",
        "HDFC Bank Ltd.",
        [
            "Koramangala 4th Block Branch, Bengaluru, Karnataka - 560034",
            "IFSC: HDFC0000053 | MICR: 560240008",
            "Customer Care: 1800 202 6161",
        ],
        [
            ("Statement Date:", "28-12-2026"),
            ("Account Number:", "50200048192734"),
            ("Statement Period:", "01-12-2026 to 28-12-2026"),
            ("Currency:", "INR"),
        ],
    )

    y = draw_party_box(
        c,
        y,
        "ACCOUNT HOLDER",
        BUYER_NAME,
        [
            BUYER_ADDRESS,
            "Account Type: Current Account | Opening Balance: Rs. 2,50,000.00 | Closing Balance: Rs. 3,12,500.00",
        ],
    )

    # Opening: 250,000.00
    # + 150,000.00 = 400,000.00
    # -  59,000.00 = 341,000.00
    # -  25,000.00 = 316,000.00
    # +  20,000.00 = 336,000.00
    # -  23,500.00 = 312,500.00
    table_data = [
        ["Date", "Description", "Reference", "Debit (INR)", "Credit (INR)", "Balance (INR)"],
        ["02-12-2026", "NEFT Cr - Client Retainer", "UTR6340112201", "", "1,50,000.00", "4,00,000.00"],
        ["08-12-2026", "NEFT Dr - Kaveri Tech Systems", "UTR6345990012", "59,000.00", "", "3,41,000.00"],
        ["14-12-2026", "UPI Dr - Nandi Hospitality", "UPI6348811209", "25,000.00", "", "3,16,000.00"],
        ["20-12-2026", "IMPS Cr - Security Refund", "IMPS635100443", "", "20,000.00", "3,36,000.00"],
        ["26-12-2026", "NEFT Dr - Office Rent Dec", "UTR6355221190", "23,500.00", "", "3,12,500.00"],
    ]
    y = draw_table(
        c,
        y,
        table_data,
        [22 * mm, 52 * mm, 28 * mm, 24 * mm, 24 * mm, 24 * mm],
        {3, 4, 5},
    )

    y = draw_totals_block(
        c,
        y,
        [
            ("Opening Balance:", "Rs. 2,50,000.00", False),
            ("Total Credits:", "Rs. 1,70,000.00", False),
            ("Total Debits:", "Rs. 1,07,500.00", False),
            ("Closing Balance:", "Rs. 3,12,500.00", True),
        ],
    )

    draw_footer(
        c,
        "HDFC Bank Ltd.",
        ["This is a system-generated statement and does not require a physical signature."],
    )
    c.save()
    return path


def verify_all() -> bool:
    """Run QlamAI reader, classifier, rule extractor, and validator on all 9 PDFs."""
    from app.pipeline.reader import read_document
    from app.pipeline.classify import classify
    from app.pipeline.extract_rules import extract_rules
    from app.pipeline.validate import validate, ValidationContext, decide_status

    bank_stmt = {
        "account_holder": BUYER_NAME,
        "account_number": "50200048192734",
        "statement_period_start": "2026-12-01",
        "statement_period_end": "2026-12-28",
        "opening_balance": 250000.0,
        "closing_balance": 312500.0,
        "transactions": [
            {"transaction_date": "02-12-2026", "description": "NEFT Cr - Client Retainer", "credit": 150000.0, "debit": None, "balance": 400000.0, "reference": "UTR6340112201"},
            {"transaction_date": "08-12-2026", "description": "NEFT Dr - Kaveri Tech Systems", "credit": None, "debit": 59000.0, "balance": 341000.0, "reference": "UTR6345990012"},
            {"transaction_date": "14-12-2026", "description": "UPI Dr - Nandi Hospitality", "credit": None, "debit": 25000.0, "balance": 316000.0, "reference": "UPI6348811209"},
            {"transaction_date": "20-12-2026", "description": "IMPS Cr - Security Refund", "credit": 20000.0, "debit": None, "balance": 336000.0, "reference": "IMPS635100443"},
            {"transaction_date": "26-12-2026", "description": "NEFT Dr - Office Rent Dec", "credit": None, "debit": 23500.0, "balance": 312500.0, "reference": "UTR6355221190"},
        ],
    }

    expected_types = {
        "01_tax_invoice.pdf": "Tax Invoice",
        "02_invoice.pdf": "Invoice",
        "03_credit_note.pdf": "Credit Note",
        "04_debit_note.pdf": "Debit Note",
        "05_receipt.pdf": "Receipt",
        "06_quotation.pdf": "Quotation",
        "07_purchase_order.pdf": "Purchase Order",
        "08_delivery_challan.pdf": "Delivery Challan",
        "09_bank_statement.pdf": "Bank Statement",
    }

    all_ok = True
    for pdf in sorted(OUT_DIR.glob("*.pdf")):
        read_res = read_document(pdf, "pdf", 10)
        cls_res = classify(read_res.text)
        ext_res = extract_rules(read_res.text, from_ocr=(read_res.method != "pdf_text"))
        ctx = ValidationContext(
            doc_type=cls_res.doc_type,
            read_method=read_res.method,
            corrected_fields=ext_res.corrected_fields,
            raw_date=ext_res.raw_date,
            bank_statement=bank_stmt if cls_res.doc_type == "Bank Statement" else None,
        )
        flags = validate(ext_res.fields, ctx)
        status = decide_status(flags)
        exp_type = expected_types.get(pdf.name)
        type_ok = cls_res.doc_type == exp_type
        if not type_ok or status != "valid" or flags:
            all_ok = False
        flag_summary = [(fl.level, fl.code, fl.field, fl.message) for fl in flags]
        print(f"{pdf.name}: type={cls_res.doc_type!r} (expected={exp_type!r}) status={status} flags={flag_summary}")
        f = ext_res.fields
        print(f"   doc_no={f.get('doc_no')!r}, doc_date={f.get('doc_date')!r}, vendor={f.get('vendor_name')!r}, v_gstin={f.get('vendor_gstin')!r}, b_gstin={f.get('buyer_gstin')!r}, total={f.get('total')!r}")
    return all_ok


def main() -> None:
    generators = [
        generate_tax_invoice,
        generate_invoice,
        generate_credit_note,
        generate_debit_note,
        generate_receipt,
        generate_quotation,
        generate_purchase_order,
        generate_delivery_challan,
        generate_bank_statement,
    ]
    for gen in generators:
        p = gen()
        print(f"Generated: {p.name}")

    if "--verify" in sys.argv:
        ok = verify_all()
        if not ok:
            sys.exit(1)


if __name__ == "__main__":
    main()
