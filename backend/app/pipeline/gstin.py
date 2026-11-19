"""GSTIN utilities: format check, checksum, state lookup, OCR repair."""
import re
from dataclasses import dataclass
from typing import Optional

CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")

STATES = {
    "01": "Jammu & Kashmir",
    "02": "Himachal Pradesh",
    "03": "Punjab",
    "04": "Chandigarh",
    "05": "Uttarakhand",
    "06": "Haryana",
    "07": "Delhi",
    "08": "Rajasthan",
    "09": "Uttar Pradesh",
    "10": "Bihar",
    "11": "Sikkim",
    "12": "Arunachal Pradesh",
    "13": "Nagaland",
    "14": "Manipur",
    "15": "Mizoram",
    "16": "Tripura",
    "17": "Meghalaya",
    "18": "Assam",
    "19": "West Bengal",
    "20": "Jharkhand",
    "21": "Odisha",
    "22": "Chhattisgarh",
    "23": "Madhya Pradesh",
    "24": "Gujarat",
    "25": "Daman & Diu",
    "26": "Dadra & Nagar Haveli and Daman & Diu",
    "27": "Maharashtra",
    "28": "Andhra Pradesh (old)",
    "29": "Karnataka",
    "30": "Goa",
    "31": "Lakshadweep",
    "32": "Kerala",
    "33": "Tamil Nadu",
    "34": "Puducherry",
    "35": "Andaman & Nicobar Islands",
    "36": "Telangana",
    "37": "Andhra Pradesh",
    "38": "Ladakh",
    "97": "Other Territory",
    "99": "Centre Jurisdiction",
}


def check_char(first14: str) -> str:
    """Return the expected 15th character for the first 14 characters of a GSTIN."""
    total = 0
    for i, ch in enumerate(first14[:14]):
        product = CHARS.index(ch) * (2 if i % 2 else 1)
        total += product // 36 + product % 36
    return CHARS[(36 - total % 36) % 36]


@dataclass
class GstinResult:
    value: str
    format_ok: bool
    checksum_ok: bool
    expected_last: Optional[str]
    state_code: str
    state_name: Optional[str]
    pan: Optional[str]


def check_gstin(raw: str) -> GstinResult:
    g = re.sub(r"[^0-9A-Z]", "", (raw or "").upper())
    fmt = bool(GSTIN_RE.match(g))
    expected = check_char(g) if fmt else None
    return GstinResult(
        value=g,
        format_ok=fmt,
        checksum_ok=fmt and expected == g[14],
        expected_last=expected,
        state_code=g[:2],
        state_name=STATES.get(g[:2]),
        pan=g[2:12] if fmt else None,
    )


# OCR often confuses these characters. Fix them only where the GSTIN pattern
# says a digit (D) or a letter (A) must be.
_TO_DIGIT = {
    "O": "0", "D": "0", "Q": "0", "I": "1", "L": "1", "T": "1",
    "Z": "2", "S": "5", "B": "8", "G": "6"
}
_TO_ALPHA = {"0": "O", "1": "I", "2": "Z", "5": "S", "8": "B", "6": "G", "4": "A"}
_PATTERN = "DDAAAAADDDDAXZX"  # D=digit, A=letter, X=either, Z=literal Z


def repair_ocr(token: str) -> tuple[str, bool]:
    """Return (repaired_value, was_changed). Only use on OCR text, never on digital PDFs."""
    t = re.sub(r"[^0-9A-Z]", "", token.upper())[:15]
    if len(t) != 15:
        return t, False
    out, changed = [], False
    for ch, kind in zip(t, _PATTERN):
        if kind == "D" and not ch.isdigit() and ch in _TO_DIGIT:
            ch, changed = _TO_DIGIT[ch], True
        elif kind == "A" and not ch.isalpha() and ch in _TO_ALPHA:
            ch, changed = _TO_ALPHA[ch], True
        elif kind == "Z" and ch in ("2", "7"):
            ch, changed = "Z", True
        out.append(ch)
    g = "".join(out)
    # If the checksum still fails, try swapping look-alikes in the two "either" slots.
    if GSTIN_RE.match(g) and check_char(g) != g[14]:
        swaps = {
            "0": "O", "O": "0", "1": "I", "I": "1", "5": "S",
            "S": "5", "8": "B", "B": "8", "2": "Z", "Z": "2"
        }
        for i in (14, 12):
            if g[i] in swaps:
                cand = g[:i] + swaps[g[i]] + g[i + 1:]
                if GSTIN_RE.match(cand) and check_char(cand) == cand[14]:
                    return cand, True
    return g, changed
