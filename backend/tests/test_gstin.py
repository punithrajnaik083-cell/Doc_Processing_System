"""Unit tests for GSTIN utilities and OCR repair."""
from app.pipeline.gstin import check_gstin, repair_ocr


def test_valid_gstins():
    valid_list = [
        "29AAGCS4821K1Z0",
        "30AAKFK3365H1ZH",
        "29ABCFU2290D1Z6",
        "27AAFCN5514R1ZW",
        "29AAECC9087L1ZW",
        "29AABFS7764P1Z9",
        "29AADCM4410Q1Z4",
        "29AFGPM2231C1ZU",
    ]
    for g in valid_list:
        res = check_gstin(g)
        assert res.format_ok, f"{g} failed format check"
        assert res.checksum_ok, f"{g} failed checksum check"
        assert res.state_name is not None


def test_invalid_checksum():
    # 30AAKFK3365H1Z4 has valid format but checksum should be H
    res = check_gstin("30AAKFK3365H1Z4")
    assert res.format_ok
    assert not res.checksum_ok
    assert res.expected_last == "H"


def test_repair_ocr():
    # 29ABCFU2290D176 -> 29ABCFU2290D1Z6
    repaired, changed = repair_ocr("29ABCFU2290D176")
    assert repaired == "29ABCFU2290D1Z6"
    assert changed is True

    # 29AAGCS4821K1ZO -> 29AAGCS4821K1Z0
    repaired2, changed2 = repair_ocr("29AAGCS4821K1ZO")
    assert repaired2 == "29AAGCS4821K1Z0"
    assert changed2 is True


def test_format_failures():
    # 14 character string fails format
    res = check_gstin("29AAGCS4821K1Z")
    assert not res.format_ok
    assert not res.checksum_ok

    # State code 45 has no state name
    res2 = check_gstin("45AAGCS4821K1Z0")
    assert res2.state_name is None
