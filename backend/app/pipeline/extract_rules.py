"""Rule-based extractor implementing exact pattern matching from Appendix C."""
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from app.pipeline import gstin

@dataclass
class RulesResult:
    fields: dict
    corrected_fields: list[str]
    raw_date: Optional[str]


MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}

# 1. Document Number Pattern
DOC_NO_PATTERN = re.compile(
    r"\b(?:invoice|inv|bill|receipt|voucher|credit\s*note|debit\s*note|purchase\s*order|order|p\.?o|quotation|quote|challan)\s*(?:no(?![a-z])\.?|number|num(?![a-z])\.?|#)\s*[:#\-.]?\s*([A-Z0-9][A-Z0-9\-/]{0,30})",
    re.IGNORECASE,
)

# 2. Date Patterns
DATE_PATS = [
    re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})"),
    re.compile(r"(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})"),
    re.compile(r"(\d{1,2})(?:st|nd|rd|th)?[\s\-]*([a-z]{3})[a-z]*\.?[\s\-,]*(\d{2,4})", re.IGNORECASE),
    re.compile(r"([a-z]{3})[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})", re.IGNORECASE),
]

LABEL_DATE_A = re.compile(r"\b(?:invoice|bill|receipt|document|doc|voucher)\s*date", re.IGNORECASE)
LABEL_DATE_B = re.compile(r"date\s*of\s*(?:issue|invoice)", re.IGNORECASE)
LABEL_DATE_C = re.compile(r"\bdated\b", re.IGNORECASE)
LABEL_DATE_D = re.compile(r"(?<!due\s)(?<!delivery\s)(?<!order\s)(?<!expiry\s)\bdate\b", re.IGNORECASE)

# 3. GSTINs
GSTIN_LABEL_RE = re.compile(
    r"(?:GSTIN|GST\s*IN|GST\s*NO\.?|GST\s*NUMBER|GST\s*REGN?\.?\s*NO\.?)\s*[:.\-]?\s*([0-9A-Z][0-9A-Z \-]{13,24})",
    re.IGNORECASE,
)
GSTIN_BARE_RE = re.compile(r"\b[0-9A-Z]{15}\b")
BUYER_MARKER_RE = re.compile(
    r"\b(?:BILL(?:ED)?\s*TO|BUYER|CUSTOMER|SHIP(?:PED)?\s*TO|CONSIGNEE|SOLD\s*TO|DETAILS\s*OF\s*RECEIVER)\b",
    re.IGNORECASE,
)

# 4. Vendor Name
COMPANY_WORDS = {
    "pvt", "private", "ltd", "limited", "llp", "inc", "trader", "traders",
    "enterprise", "enterprises", "services", "solutions", "store", "stores",
    "agency", "agencies", "industries", "supply", "supplies", "co.", "co", "company",
    "sons", "cafe", "restaurant", "hotel", "mart", "associates", "export", "exports",
    "technologies", "systems", "pharma", "medicals", "electricals", "motors", "textiles"
}

SKIP_TITLES = {
    "tax invoice", "invoice", "bill of supply", "cash memo", "cash receipt",
    "receipt", "original", "duplicate", "triplicate", "estimate", "quotation",
    "purchase order", "credit note", "debit note", "delivery challan", "bill"
}

SKIP_VENDOR_SUBSTRINGS = ["gstin", "gst no", "phone", "mobile", "tel", "email", "@", "www.", "http"]

LABEL_VENDOR = re.compile(r"\b(?:sold\s*by|seller|supplier|vendor|from)\s*[:\-]\s*(.{3,70})", re.IGNORECASE)

# 6. Place of supply
POS_RE = re.compile(r"place\s*of\s*supply\s*[:\-]?\s*([A-Za-z &]+)", re.IGNORECASE)


def parse_date_string(s: str) -> tuple[Optional[str], Optional[str]]:
    """Parse string for date, returning (iso_str, raw_matched)."""
    for pat in DATE_PATS:
        m = pat.search(s)
        if not m:
            continue
        raw_matched = m.group(0)
        groups = m.groups()

        # Group count 3
        g1, g2, g3 = groups[0], groups[1], groups[2]

        try:
            # Pattern 1: YYYY-MM-DD
            if len(g1) == 4 and g1.isdigit():
                y = int(g1)
                m_val = int(g2)
                d = int(g3)
            # Pattern 4: Mon DD YYYY
            elif g1.lower()[:3] in MONTHS:
                m_val = MONTHS[g1.lower()[:3]]
                d = int(g2)
                y = int(g3)
            # Pattern 3: DD Mon YYYY
            elif g2.lower()[:3] in MONTHS:
                d = int(g1)
                m_val = MONTHS[g2.lower()[:3]]
                y = int(g3)
            # Pattern 2: DD/MM/YYYY numeric
            else:
                d = int(g1)
                m_val = int(g2)
                y = int(g3)
                # If "month" is above 12 and "day" is 12 or less, swap them
                if m_val > 12 and d <= 12:
                    d, m_val = m_val, d

            if y < 100:
                y += 2000

            if not (1990 <= y <= 2100):
                return None, raw_matched

            dt = date(y, m_val, d)
            return dt.isoformat(), raw_matched
        except Exception:
            return None, raw_matched

    return None, None


def extract_doc_no(lines: list[str]) -> Optional[str]:
    for line in lines:
        for m in DOC_NO_PATTERN.finditer(line):
            val = m.group(1).rstrip("-/")
            # Take the first line where the captured value contains at least one digit
            if any(c.isdigit() for c in val):
                return val
    return None


def extract_doc_date(lines: list[str]) -> tuple[Optional[str], Optional[str]]:
    # Label priority check
    label_regexes = [LABEL_DATE_A, LABEL_DATE_B, LABEL_DATE_C, LABEL_DATE_D]
    for lbl_re in label_regexes:
        for line in lines:
            m = lbl_re.search(line)
            if m:
                sub = line[m.end():]
                iso_d, raw_d = parse_date_string(sub)
                if iso_d or raw_d:
                    return iso_d, raw_d

    # Fallback: first parseable date anywhere
    for line in lines:
        iso_d, raw_d = parse_date_string(line)
        if iso_d or raw_d:
            return iso_d, raw_d

    return None, None


def extract_gstins(full_text: str, from_ocr: bool) -> tuple[Optional[str], Optional[str], list[str]]:
    corrected: list[str] = []
    candidates: list[tuple[int, str]] = []

    # a) Labelled
    for m in GSTIN_LABEL_RE.finditer(full_text):
        raw = m.group(1)
        cleaned = re.sub(r"[^0-9A-Z]", "", raw.upper())[:15]
        if cleaned:
            candidates.append((m.start(), cleaned))

    # b) Bare tokens
    for m in GSTIN_BARE_RE.finditer(full_text.upper()):
        tok = m.group(0)
        pos = m.start()
        # Keep only those that match the GSTIN pattern (after repair when from_ocr)
        if from_ocr:
            rep, changed = gstin.repair_ocr(tok)
            if gstin.GSTIN_RE.match(rep):
                candidates.append((pos, rep))
                if changed:
                    corrected.append(rep)
        else:
            if gstin.GSTIN_RE.match(tok):
                candidates.append((pos, tok))

    # If from_ocr, repair candidate tokens and note changes
    repaired_candidates: list[tuple[int, str]] = []
    for pos, tok in candidates:
        if from_ocr:
            rep, changed = gstin.repair_ocr(tok)
            if changed and rep not in corrected:
                corrected.append(rep)
            repaired_candidates.append((pos, rep))
        else:
            repaired_candidates.append((pos, tok))

    # Remove duplicates, keep in order of appearance
    seen = set()
    ordered_gstins: list[tuple[int, str]] = []
    for pos, val in sorted(repaired_candidates, key=lambda x: x[0]):
        if val not in seen:
            seen.add(val)
            ordered_gstins.append((pos, val))

    if not ordered_gstins:
        return None, None, corrected

    # Find position of first buyer marker
    buyer_marker_match = BUYER_MARKER_RE.search(full_text)
    if buyer_marker_match:
        marker_pos = buyer_marker_match.start()
        before = [val for pos, val in ordered_gstins if pos < marker_pos]
        after = [val for pos, val in ordered_gstins if pos >= marker_pos]

        vendor = before[0] if before else (ordered_gstins[0][1] if ordered_gstins else None)
        buyer = after[0] if after else None
    else:
        vendor = ordered_gstins[0][1] if len(ordered_gstins) > 0 else None
        buyer = ordered_gstins[1][1] if len(ordered_gstins) > 1 else None

    # Mark corrected field names
    corrected_fields: list[str] = []
    if vendor and vendor in corrected:
        corrected_fields.append("vendor_gstin")
    if buyer and buyer in corrected:
        corrected_fields.append("buyer_gstin")

    return vendor, buyer, corrected_fields


def extract_vendor_name(lines: list[str]) -> Optional[str]:
    # a) Labelled
    for line in lines:
        m = LABEL_VENDOR.search(line)
        if m:
            val = m.group(1).strip()
            if sum(1 for c in val if c.isalpha()) >= 3:
                return _clean_vendor_name(val)

    # b) Score first 8 lines
    best_line = None
    best_score = -999.0

    for idx, line in enumerate(lines[:8]):
        cleaned_line = line.strip()
        lower = cleaned_line.lower()

        # Skip document titles
        if lower in SKIP_TITLES:
            continue

        # Skip lines with contact/tax info
        if any(sub in lower for sub in SKIP_VENDOR_SUBSTRINGS):
            continue

        letters = sum(1 for c in cleaned_line if c.isalpha())
        digits = sum(1 for c in cleaned_line if c.isdigit())
        if letters < 4 or digits > letters:
            continue

        score = -0.4 * idx

        # Company word check
        words = re.findall(r"\b[a-z\.]+\b", lower)
        if any(w in COMPANY_WORDS for w in words):
            score += 3.0

        if cleaned_line.isupper() and letters >= 4:
            score += 1.0

        if "," in cleaned_line:
            score -= 1.5

        if score > best_score:
            best_score = score
            best_line = cleaned_line

    if best_line:
        return _clean_vendor_name(best_line)
    return None


def _clean_vendor_name(name: str) -> str:
    # Cut at 3+ spaces (column gap)
    parts = re.split(r"\s{3,}", name)
    cleaned = parts[0].strip()
    # Trim punctuation
    cleaned = cleaned.strip(" ,.-:#")
    # Collapse spaces
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned


def extract_buyer_name(lines: list[str]) -> Optional[str]:
    for idx, line in enumerate(lines):
        m = BUYER_MARKER_RE.search(line)
        if not m:
            continue

        # Check text after marker on same line
        after_text = line[m.end():].strip()
        after_text = after_text.lstrip(" :.-")
        if sum(1 for c in after_text if c.isalpha()) >= 3 and not GSTIN_LABEL_RE.search(after_text):
            return _clean_vendor_name(after_text)

        # Look at most 2 lines down
        for j in range(idx + 1, min(idx + 3, len(lines))):
            next_line = lines[j].strip()
            if not next_line:
                continue
            if GSTIN_LABEL_RE.search(next_line) or GSTIN_BARE_RE.search(next_line):
                continue
            if sum(1 for c in next_line if c.isalpha()) >= 3:
                return _clean_vendor_name(next_line)
        break

    return None


def extract_place_of_supply(full_text: str) -> Optional[str]:
    m = POS_RE.search(full_text)
    if not m:
        return None
    raw = m.group(1).strip()
    # Drop trailing "(29)"-style code
    cleaned = re.sub(r"\s*\(\d{1,2}\)$", "", raw).strip()
    return cleaned if cleaned else None


# 7. Amounts
AMOUNT_NEXT_LABEL = re.compile(
    r"\b(?:cgst|sgst|utgst|igst|cess|sub\s*-?\s*total|total|round\s*-?\s*off|taxable|discount)\b",
    re.IGNORECASE,
)
AMOUNT_NUM_RE = re.compile(r"(-\s*)?(\d{1,3}(?:,\d{2,3})+(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)")

SKIP_TOTAL_LINE_RE = re.compile(
    r"(?:sub\s*-?\s*total|total\s*(?:tax|gst|qty|quantity|items?|cgst|sgst|igst|discount|in\s*words)|taxable|before\s*tax|amount\s*in\s*words)",
    re.IGNORECASE,
)

AMOUNT_LABEL_PATTERNS = {
    "subtotal": [
        re.compile(r"sub\s*-?\s*total", re.IGNORECASE),
        re.compile(r"taxable\s*(?:value|amount)", re.IGNORECASE),
        re.compile(r"(?:amount|total)\s*before\s*tax", re.IGNORECASE),
    ],
    "cgst": [re.compile(r"\bcgst\b", re.IGNORECASE)],
    "sgst": [re.compile(r"\b(?:sgst|utgst)\b", re.IGNORECASE)],
    "igst": [re.compile(r"\bigst\b", re.IGNORECASE)],
    "round_off": [
        re.compile(r"round(?:ing)?\s*-?\s*off", re.IGNORECASE),
        re.compile(r"\brounding\b", re.IGNORECASE),
    ],
    "total": [
        re.compile(r"grand\s*total", re.IGNORECASE),
        re.compile(r"(?:total\s*)?amount\s*payable", re.IGNORECASE),
        re.compile(r"net\s*payable", re.IGNORECASE),
        re.compile(r"payable\s*amount", re.IGNORECASE),
        re.compile(r"total\s*amount", re.IGNORECASE),
        re.compile(r"invoice\s*total", re.IGNORECASE),
        re.compile(r"invoice\s*value", re.IGNORECASE),
        re.compile(r"bill\s*amount", re.IGNORECASE),
        re.compile(r"net\s*amount", re.IGNORECASE),
        re.compile(r"\btotal\b", re.IGNORECASE),
    ],
}


def amount_after(line: str, m_end: int) -> Optional[Decimal]:
    text_after = line[m_end:]
    # Cut at next label from 2nd char
    if len(text_after) > 1:
        next_m = AMOUNT_NEXT_LABEL.search(text_after[1:])
        if next_m:
            text_after = text_after[:next_m.start() + 1]

    # Remove percentages like 9% or 18% and @
    cleaned = re.sub(r"\d+(?:\.\d+)?\s*%", "", text_after)
    cleaned = cleaned.replace("@", "")

    # Find numbers
    matches = list(AMOUNT_NUM_RE.finditer(cleaned))
    if not matches:
        return None

    last_m = matches[-1]
    has_minus = bool(last_m.group(1))
    num_str = last_m.group(2).replace(",", "")

    try:
        val = Decimal(num_str).quantize(Decimal("0.01"))
        return -val if has_minus else val
    except Exception:
        return None


def extract_amounts(lines: list[str]) -> dict[str, Optional[Decimal]]:
    results: dict[str, Optional[Decimal]] = {}

    for field, label_pats in AMOUNT_LABEL_PATTERNS.items():
        val = None
        for pat in label_pats:
            last_line_match = None
            for line in lines:
                if field == "total" and SKIP_TOTAL_LINE_RE.search(line):
                    continue
                for m in pat.finditer(line):
                    amt = amount_after(line, m.end())
                    if amt is not None:
                        last_line_match = amt
            if last_line_match is not None:
                val = last_line_match
                break
        results[field] = val

    return results


def extract_currency(text: str) -> str:
    if re.search(r"\bUSD\b|US\$|\$\s*\d", text, re.IGNORECASE):
        return "USD"
    return "INR"


def extract_rules(text: str, from_ocr: bool) -> RulesResult:
    """
    Pure extractor based on regex rules from Appendix C.
    """
    raw_lines = [re.sub(r"\|", " ", line).strip() for line in (text or "").splitlines()]
    lines = [line for line in raw_lines if line]
    full_text = "\n".join(lines)

    # 1. Document Number
    doc_no = extract_doc_no(lines)

    # 2. Date
    doc_date, raw_date = extract_doc_date(lines)

    # 3. GSTINs
    vendor_gstin, buyer_gstin, corrected_fields = extract_gstins(full_text, from_ocr)

    # 4. Vendor Name
    vendor_name = extract_vendor_name(lines)

    # 5. Buyer Name
    buyer_name = extract_buyer_name(lines)

    # 6. Place of supply
    place_of_supply = extract_place_of_supply(full_text)

    # 7. Amounts
    amounts = extract_amounts(lines)

    # 8. Currency
    currency = extract_currency(full_text)

    fields = {
        "doc_no": doc_no,
        "doc_date": doc_date,
        "vendor_name": vendor_name,
        "vendor_gstin": vendor_gstin,
        "buyer_name": buyer_name,
        "buyer_gstin": buyer_gstin,
        "place_of_supply": place_of_supply,
        "subtotal": amounts.get("subtotal"),
        "cgst": amounts.get("cgst"),
        "sgst": amounts.get("sgst"),
        "igst": amounts.get("igst"),
        "round_off": amounts.get("round_off"),
        "total": amounts.get("total"),
        "currency": currency,
    }

    return RulesResult(fields=fields, corrected_fields=corrected_fields, raw_date=raw_date)
