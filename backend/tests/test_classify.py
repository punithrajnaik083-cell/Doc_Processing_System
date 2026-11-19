"""Unit tests for document classifier against Appendix D fixtures."""
from pathlib import Path
from app.pipeline.classify import classify

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_classify_shree_ganesh():
    text = (FIXTURES_DIR / "s1_shree_ganesh.txt").read_text(encoding="utf-8")
    res = classify(text)
    assert res.doc_type == "Tax Invoice"
    assert res.score >= 6


def test_classify_konkan():
    text = (FIXTURES_DIR / "s2_konkan.txt").read_text(encoding="utf-8")
    res = classify(text)
    assert res.doc_type == "Tax Invoice"


def test_classify_udupi_sagar():
    text = (FIXTURES_DIR / "s3_udupi_sagar.txt").read_text(encoding="utf-8")
    res = classify(text)
    assert res.doc_type == "Receipt"


def test_classify_nexus():
    text = (FIXTURES_DIR / "s4_nexus.txt").read_text(encoding="utf-8")
    res = classify(text)
    assert res.doc_type == "Tax Invoice"


def test_classify_offsite_notes():
    text = (FIXTURES_DIR / "s6_offsite_notes.txt").read_text(encoding="utf-8")
    res = classify(text)
    assert res.doc_type == "Unknown"
    assert res.score < 3


def test_classify_sahyadri():
    text = (FIXTURES_DIR / "s8_sahyadri.txt").read_text(encoding="utf-8")
    res = classify(text)
    assert res.doc_type == "Tax Invoice"


def test_classify_mangala():
    text = (FIXTURES_DIR / "s9_mangala.txt").read_text(encoding="utf-8")
    res = classify(text)
    assert res.doc_type == "Invoice"
