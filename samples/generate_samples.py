
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from docx import Document
import textwrap

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "files"
OUT.mkdir(parents=True, exist_ok=True)

WIDTH, HEIGHT = 1240, 1754

def get_font(size):
    candidates = [
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibri.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()

def create_invoice(filename, vendor, gstin, invoice_no, date,
                   buyer, items, gst_percent=18, note=None):
    img = Image.new("RGB", (WIDTH, HEIGHT), "white")
    draw = ImageDraw.Draw(img)

    title_font = get_font(42)
    heading_font = get_font(30)
    text_font = get_font(26)
    small_font = get_font(22)

    margin = 80
    y = 80

    draw.text((margin, y), vendor, fill="black", font=title_font)
    y += 75

    draw.text((margin, y), "TAX INVOICE", fill="black", font=heading_font)
    y += 60

    draw.text((margin, y), f"GSTIN: {gstin}", fill="black", font=text_font)
    y += 55

    draw.text((margin, y), f"Invoice No: {invoice_no}", fill="black", font=text_font)
    y += 45

    draw.text((margin, y), f"Date: {date}", fill="black", font=text_font)
    y += 70

    draw.text((margin, y), f"Bill To: {buyer}", fill="black", font=heading_font)
    y += 65

    draw.text((margin, y), "Description", fill="black", font=heading_font)
    draw.text((750, y), "Qty", fill="black", font=heading_font)
    draw.text((900, y), "Price", fill="black", font=heading_font)
    y += 50

    draw.line((margin, y, WIDTH - margin, y), fill="black", width=3)
    y += 25

    subtotal = 0

    for description, quantity, price in items:
        amount = quantity * price
        subtotal += amount

        draw.text((margin, y), description, fill="black", font=text_font)
        draw.text((750, y), str(quantity), fill="black", font=text_font)
        draw.text((900, y), f"{price:.2f}", fill="black", font=text_font)
        y += 60

    cgst_percent = gst_percent / 2
    sgst_percent = gst_percent / 2

    cgst_amount = round(subtotal * cgst_percent / 100, 2)
    sgst_amount = round(subtotal * sgst_percent / 100, 2)

    total = round(subtotal + cgst_amount + sgst_amount, 2)

    y += 50
    draw.line((margin, y, WIDTH - margin, y), fill="black", width=3)
    y += 40

    draw.text((margin, y), f"Subtotal: Rs. {subtotal:.2f}",
            fill="black", font=text_font)
    y += 55

    draw.text((margin, y), f"CGST ({cgst_percent}%): Rs. {cgst_amount:.2f}",
            fill="black", font=text_font)
    y += 55

    draw.text((margin, y), f"SGST ({sgst_percent}%): Rs. {sgst_amount:.2f}",
            fill="black", font=text_font)
    y += 55

    draw.text((margin, y), f"Total: Rs. {total:.2f}",
            fill="black", font=heading_font)
    y += 80
    if note:
        for line in textwrap.wrap(note, width=55):
            draw.text((margin, y), line, fill="black", font=small_font)
            y += 40

    draw.text((margin, HEIGHT - 100), "Thank you for your business!",
              fill="black", font=small_font)

    img.save(OUT / filename)
    return img

# 1. Shree Ganesh invoice
create_invoice(
    "shree-ganesh.png",
    "Shree Ganesh Traders",
    "29ABCDE1234F1ZW",
    "SGT-2026-101",
    "18-11-2026",
    "QlamAI Solutions",
    [("Office Supplies", 10, 500),
     ("Printer Paper", 5, 200)],
)

# 2. Konkan invoice
create_invoice(
    "konkan.png",
    "Konkan Enterprises",
    "30AAKFK3365H1ZH",
    "KON-2026-014",
    "19-11-2026",
    "QlamAI Solutions",
    [("Computer Accessories", 10, 2000),
     ("Office Furniture", 5, 5000)],
)

# 3. Udupi Sagar invoice
create_invoice(
    "udupi-sagar.png",
    "Udupi Sagar Supplies",
    "29AABCU9603R1ZJ",
    "USS-2026-021",
    "17-11-2026",
    "QlamAI Solutions",
    [("Stationery", 20, 150),
     ("Files", 10, 100)],
)

# 4. Nexus invoice
create_invoice(
    "nexus.png",
    "Nexus Technologies",
    "29AAACN1234C1ZZ",
    "NEX-2026-033",
    "20-11-2026",
    "QlamAI Solutions",
    [("Software Services", 1, 25000),
     ("Technical Support", 1, 5000)],
)

# 5. Offsite notes - deliberately not a conventional invoice
create_invoice(
    "offsite-notes.png",
    "Offsite Meeting Notes",
    "UNKNOWN",
    "NOTES-001",
    "20-11-2026",
    "QlamAI Solutions",
    [("Meeting Expenses", 1, 1000)],
    note="Meeting notes and expense details. "
         "This document is not a formal tax invoice.",
)

# 6. Mangala invoice - deliberately low quality scan
mangala = create_invoice(
    "mangala-source.png",
    "Mangala Stores",
    "29ABCDE5678F1Z8",
    "MAN-2026-044",
    "21-11-2026",
    "QlamAI Solutions",
    [("Office Supplies", 5, 800)],
)

# Rotate slightly to simulate a scanned document
mangala_rotated = mangala.rotate(
    0.8, expand=False, fillcolor="white"
)
mangala_rotated.save(OUT / "mangala-scanned.jpg", quality=55)

# 7. Sahyadri digital invoice - create a real text-layer PDF
sahyadri_path = OUT / "sahyadri-digital.pdf"
pdf = canvas.Canvas(str(sahyadri_path), pagesize=A4)
page_width, page_height = A4

pdf.setFont("Helvetica-Bold", 22)
pdf.drawString(50, page_height - 70, "Sahyadri Digital")
pdf.setFont("Helvetica-Bold", 16)
pdf.drawString(50, page_height - 120, "TAX INVOICE")
pdf.setFont("Helvetica", 12)

lines = [
    "GSTIN: 29AAACS1234A1ZY",
    "Invoice No: SD-2026-055",
    "Date: 22-11-2026",
    "Bill To: QlamAI Solutions",
    "",
    "Description: Cloud Services",
    "Quantity: 1",
    "Unit Price: Rs. 10000.00",
    "Subtotal: Rs. 10000.00",
    "GST (18%): Rs. 1800.00",
    "Total: Rs. 11800.00",
]

y = page_height - 170
for line in lines:
    pdf.drawString(50, y, line)
    y -= 30

pdf.save()

# 8. Vendor agreement - Word document, not an invoice
doc = Document()
doc.add_heading("Vendor Agreement", 0)
doc.add_paragraph("Agreement between QlamAI Solutions and Vendor.")
doc.add_heading("Terms and Conditions", level=1)
doc.add_paragraph(
    "This document outlines the service relationship, "
    "delivery terms, payment terms and responsibilities."
)
doc.add_paragraph("Effective Date: 23 November 2026")
doc.add_paragraph("This is an agreement document, not a tax invoice.")
doc.save(OUT / "vendor-agreement.docx")

# 9. Additional invoice
create_invoice(
    "blue-peak.png",
    "Blue Peak Office Supplies",
    "29AABCU9603R1ZJ",
    "BPOS-2026-027",
    "19-11-2026",
    "QlamAI Solutions",
    [("Office Chairs", 10, 1000),
     ("Desk", 2, 5000)],
)

print("Sample files generated in:", OUT)
print("Generated files:")
for file in sorted(OUT.iterdir()):
    print("-", file.name)
 
