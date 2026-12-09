"""Unit tests for rule-based extractor against Appendix D sample fixtures."""
from decimal import Decimal
from pathlib import Path
from app.pipeline.extract_rules import extract_rules

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_extract_s1_shree_ganesh():
    text = (FIXTURES_DIR / "s1_shree_ganesh.txt").read_text(encoding="utf-8")
    res = extract_rules(text, from_ocr=False)
    f = res.fields

    assert f["doc_no"] == "SGT/26-27/0418"
    assert f["doc_date"] == "2026-10-28"
    assert f["vendor_name"].lower() == "shree ganesh traders"
    assert f["vendor_gstin"] == "29AAGCS4821K1Z0"
    assert f["buyer_name"].lower() == "coastal tech solutions pvt ltd"
    assert f["buyer_gstin"] == "29AAECC9087L1ZW"
    assert f["place_of_supply"] == "Karnataka"
    assert f["subtotal"] == Decimal("8810.00")
    assert f["cgst"] == Decimal("792.90")
    assert f["sgst"] == Decimal("792.90")
    assert f["round_off"] == Decimal("-0.80")
    assert f["total"] == Decimal("10395.00")
    assert f["currency"] == "INR"


def test_extract_s2_konkan():
    text = (FIXTURES_DIR / "s2_konkan.txt").read_text(encoding="utf-8")
    res = extract_rules(text, from_ocr=False)
    f = res.fields

    assert f["doc_no"] == "KOS-1187"
    assert f["doc_date"] == "2026-10-15"
    assert f["vendor_name"].lower() == "konkan office supplies"
    assert f["vendor_gstin"] == "30AAKFK3365H1Z4"
    assert f["buyer_gstin"] == "29AAECC9087L1ZW"
    assert f["place_of_supply"] == "Karnataka"
    assert f["subtotal"] == Decimal("38700.00")
    assert f["igst"] == Decimal("6966.00")
    assert f["total"] == Decimal("46566.00")


def test_extract_s3_udupi_sagar():
    text = (FIXTURES_DIR / "s3_udupi_sagar.txt").read_text(encoding="utf-8")
    res = extract_rules(text, from_ocr=True)
    f = res.fields

    assert f["doc_no"] == "7731"
    assert f["doc_date"] == "2026-11-01"
    assert f["vendor_name"].lower() == "udupi sagar veg restaurant"
    assert f["vendor_gstin"] == "29ABCFU2290D1Z6"
    assert f["subtotal"] == Decimal("370.00")
    assert f["cgst"] == Decimal("9.25")
    assert f["sgst"] == Decimal("9.25")
    assert f["total"] == Decimal("388.50")


def test_extract_s4_nexus():
    text = (FIXTURES_DIR / "s4_nexus.txt").read_text(encoding="utf-8")
    res = extract_rules(text, from_ocr=False)
    f = res.fields

    assert f["doc_no"] is None  # Nexus has no invoice no
    assert f["doc_date"] == "2026-10-30"
    assert f["vendor_name"].lower() == "nexus cloud services pvt ltd"
    assert f["vendor_gstin"] == "27AAFCN5514R1ZW"
    assert f["buyer_gstin"] == "29AAECC9087L1ZW"
    assert f["place_of_supply"] == "Karnataka"
    assert f["subtotal"] == Decimal("17500.00")
    assert f["cgst"] == Decimal("1575.00")
    assert f["sgst"] == Decimal("1575.00")
    assert f["total"] == Decimal("20650.00")


def test_extract_s8_sahyadri():
    text = (FIXTURES_DIR / "s8_sahyadri.txt").read_text(encoding="utf-8")
    res = extract_rules(text, from_ocr=False)
    f = res.fields

    assert f["doc_no"] == "SE/1042"
    assert f["doc_date"] == "2026-11-02"
    assert f["vendor_name"].lower() == "sahyadri electricals"
    assert f["vendor_gstin"] == "29AABFS7764P1Z9"
    assert f["buyer_name"].lower() == "malnad agro foods pvt ltd"
    assert f["buyer_gstin"] == "29AADCM4410Q1Z4"
    assert f["subtotal"] == Decimal("44600.00")
    assert f["cgst"] == Decimal("4014.00")
    assert f["sgst"] == Decimal("4014.00")
    assert f["total"] == Decimal("52628.00")


def test_extract_s9_mangala():
    text = (FIXTURES_DIR / "s9_mangala.txt").read_text(encoding="utf-8")
    res = extract_rules(text, from_ocr=True)
    f = res.fields

    assert f["doc_no"] == "MM-5521"
    assert f["doc_date"] == "2026-10-31"
    assert f["vendor_name"].lower() == "mangala medicals"
    assert f["vendor_gstin"] == "29AFGPM2231C1ZU"
    assert f["buyer_name"].lower() == "walk-in customer"
    assert f["subtotal"] == Decimal("600.00")
    assert f["cgst"] == Decimal("36.00")
    assert f["sgst"] == Decimal("36.00")
    assert f["total"] == Decimal("672.00")

def test_extract_generic_gst():
    text = """
    TAX INVOICE
    Vendor: Sahyadri Digital
    Invoice No: SD-2026-055
    Date: 22-11-2026
    Subtotal: Rs. 10000.00
    GST (18%): Rs. 1800.00
    Total: Rs. 11800.00
    """
    res = extract_rules(text, from_ocr=False)
    f = res.fields

    assert f["subtotal"] == Decimal("10000.00")
    assert f["total"] == Decimal("11800.00")

def test_extract_generic_gst():
    text = """
    TAX INVOICE
    Vendor: Sahyadri Digital
    Invoice No: SD-2026-055
    Date: 22-11-2026
    Subtotal: Rs. 10000.00
    GST (18%): Rs. 1800.00
    Total: Rs. 11800.00
    """
    res = extract_rules(text, from_ocr=False)
    f = res.fields

    assert f["subtotal"] == Decimal("10000.00")
    assert f["total"] == Decimal("11800.00")
