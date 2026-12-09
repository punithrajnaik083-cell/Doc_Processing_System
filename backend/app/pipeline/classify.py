
"""Document classification based on weighted keyword scoring."""
import re
from dataclasses import dataclass
from typing import NamedTuple


@dataclass
class ClassifyResult:
    doc_type: str
    score: int
    matched: list[str]


class RuleSignal(NamedTuple):
    pattern: str
    weight: int
    name: str


CATEGORY_SIGNALS: dict[str, list[RuleSignal]] = {
    "Tax Invoice": [
        RuleSignal(r"\btax\s+invoice\b", 10, "tax invoice"),
        RuleSignal(r"\bgst\s+invoice\b", 8, "GST invoice"),
    ],
    "Invoice": [
        RuleSignal(r"\binvoice\b", 3, "invoice"),
        RuleSignal(r"\binvoice\s*(?:no|number|#|date)\b", 2, "invoice no/date"),
        RuleSignal(r"\b(?:bill|billed)\s+to\b", 1, "bill to"),
        RuleSignal(r"\b(?:hsn|sac)\b", 1, "HSN/SAC"),
        RuleSignal(r"\bgstin\b", 1, "GSTIN"),
        RuleSignal(r"\b(?:cgst|sgst|igst)\b", 1, "CGST/SGST/IGST"),
        RuleSignal(r"\b(?:due\s+date|payment\s+terms)\b", 1, "due date/terms"),
    ],
    "Receipt": [
        RuleSignal(r"\breceipt\b", 5, "receipt"),
        RuleSignal(r"\bcash\s+memo\b", 5, "cash memo"),
        RuleSignal(r"\bpayment\s+receipt\b", 5, "payment receipt"),
        RuleSignal(r"\b(?:thank\s+you|visit\s+again)\b", 2, "thank you/visit again"),
        RuleSignal(r"\b(?:paid|payment\s+received|upi|cash)\b", 1, "paid/UPI/cash"),
        RuleSignal(r"\b(?:table|cashier|kot)\b", 1, "table/cashier/KOT"),
        RuleSignal(r"\bbill\s+no\b", 1, "bill no"),
    ],
    "Purchase Order": [
        RuleSignal(r"\bpurchase\s+order\b", 10, "purchase order"),
        RuleSignal(r"\bpo\s*(?:no|number|#)\b", 3, "PO no"),
        RuleSignal(r"\b(?:delivery\s+date|ship\s+to)\b", 1, "delivery date/ship to"),
        RuleSignal(r"\border\s+confirmation\b", 3, "order confirmation"),
    ],
    "Credit Note": [
        RuleSignal(r"\bcredit\s+note\b", 10, "credit note"),
        RuleSignal(r"\bcredit\s+memo\b", 8, "credit memo"),
    ],
    "Debit Note": [
        RuleSignal(r"\bdebit\s+note\b", 10, "debit note"),
        RuleSignal(r"\bdebit\s+memo\b", 8, "debit memo"),
    ],
    "Quotation": [
        RuleSignal(r"\b(?:quotation|quote|estimate)\b", 8, "quote/estimate"),
        RuleSignal(r"\bproforma\s+invoice\b", 8, "proforma invoice"),
        RuleSignal(r"\bvalid\s*(?:till|until|for)\b", 2, "valid till/for"),
    ],
    "Bank Statement": [
        RuleSignal(r"\b(?:statement\s+of\s+account|account\s+statement|bank\s+statement)\b", 10, "bank statement"),
        RuleSignal(r"\b(?:opening\s+balance|closing\s+balance)\b", 3, "opening/closing balance"),
        RuleSignal(r"\bifsc\b", 1, "IFSC"),
        RuleSignal(r"\b(?:withdrawal|deposit)\b", 1, "withdrawal/deposit"),
    ],
    "Delivery Challan": [
        RuleSignal(r"\bdelivery\s+challan\b", 12, "delivery challan"),
        RuleSignal(r"\bchallan\b", 8, "challan"),
        RuleSignal(r"\bmaterial\s+dispatch\b", 4, "material dispatch"),
        RuleSignal(r"\bgoods\s+dispatched\b", 4, "goods dispatched"),
        RuleSignal(r"\bdelivery\s+note\b", 4, "delivery note"),
        RuleSignal(r"\bdispatch\s+document\b", 4, "dispatch document"),
        RuleSignal(r"\bmovement\s+of\s+goods\b", 3, "movement of goods"),
    ],
    "Shipping Document": [
        RuleSignal(r"\b(?:bill\s+of\s+lading|b/l)\b", 10, "bill of lading"),
        RuleSignal(r"\b(?:airway\s+bill|air\s+waybill)\b", 10, "airway bill"),
        RuleSignal(r"\b(?:consignment\s+note|lorry\s+receipt)\b", 10, "consignment/lorry receipt"),
        RuleSignal(r"\b(?:shipping\s+document|transport\s+document)\b", 8, "shipping/transport document"),
        RuleSignal(r"\btracking\s+(?:number|no)\b", 3, "tracking number"),
        RuleSignal(r"\b(?:transporter|carrier|freight)\b", 1, "transporter/carrier/freight"),
    ],
}


# Specific document types should win over generic Invoice.
SPECIFIC_TYPES = [
    "Delivery Challan",
    "Purchase Order",
    "Credit Note",
    "Debit Note",
    "Quotation",
    "Bank Statement",
    "Shipping Document",
    "Receipt",
    "Tax Invoice",
]


def classify(text: str) -> ClassifyResult:
    """Classify text into a supported business document category."""

    if not text:
        return ClassifyResult(doc_type="Unknown", score=0, matched=[])

    lower_text = text.lower()

    # Detect documents explicitly disclaiming invoice status.
    non_invoice_phrases = [
        "not a formal tax invoice",
        "not a tax invoice",
        "not an invoice",
    ]

    normalized_text = re.sub(r"\s+", " ", lower_text)
    if any(phrase in normalized_text for phrase in non_invoice_phrases):
        return ClassifyResult(
            doc_type="Unknown",
            score=0,
            matched=["explicit non-invoice disclaimer"],
        )

    # Remove negated invoice references so disclaimers don't trigger classification.
    lower_text = re.sub(
        r"\b(?:not\s+(?:a\s+)?(?:formal\s+)?(?:tax\s+)?invoice|"
        r"not\s+a\s+formal\s+tax\s+invoice)\b",
        "",
        lower_text,
    )

    # 1. Detect explicit document titles near the beginning.
    # These are more reliable than phrases mentioned in document terms.
    header = "\n".join(lower_text.splitlines()[:12])

    explicit_headers = [
       ("Tax Invoice", r"\b(?:tax\s+invoice|gst\s+invoice)\b"),
        ("Delivery Challan", r"^\s*delivery challan\s*$"),
        ("Credit Note", r"^\s*credit note\s*$"),
        ("Debit Note", r"^\s*debit note\s*$"),
        ("Quotation", r"^\s*(?:quotation|quote|estimate)\s*$"),
        ("Purchase Order", r"^\s*purchase order\s*$"),
        ("Receipt", r"^\s*(?:payment receipt|receipt|cash memo)\s*$"),
        ("Bank Statement", r"^\s*bank statement\s*$"),
        ("Shipping Document", r"^\s*(?:shipping document|bill of lading)\s*$"),
    ]

    for category, pattern in explicit_headers:
        if re.search(pattern, header, re.MULTILINE):
            return ClassifyResult(
                doc_type=category,
                score=15,
                matched=["explicit document heading"],
            )

    # 2. Detect document-number labels near the beginning.
    header_signals = [
        ("Quotation", r"\bquotation\s*(?:no|number|#)\s*[:.]"),
        ("Purchase Order", r"\bpurchase order\s*(?:no|number|#)\s*[:.]"),
        ("Delivery Challan", r"\bdelivery challan\s*(?:no|number|#)\s*[:.]"),
        ("Credit Note", r"\bcredit note\s*(?:no|number|#)\s*[:.]"),
        ("Debit Note", r"\bdebit note\s*(?:no|number|#)\s*[:.]"),
    ]

    for category, pattern in header_signals:
        if re.search(pattern, header, re.MULTILINE):
            return ClassifyResult(
                doc_type=category,
                score=12,
                matched=["document number label"],
            )

    # 3. Weighted keyword classification fallback.
    category_scores: dict[str, int] = {}
    category_matches: dict[str, list[str]] = {}

    for category, signals in CATEGORY_SIGNALS.items():
        score = 0
        matches = []

        for signal in signals:
            if re.search(signal.pattern, lower_text, re.IGNORECASE):
                score += signal.weight
                matches.append(signal.name)

        category_scores[category] = score
        category_matches[category] = matches

    for category in SPECIFIC_TYPES:
        score = category_scores.get(category, 0)

        if category in ("Tax Invoice", "Delivery Challan"):
            if score >= 8:
                return ClassifyResult(
                    doc_type=category,
                    score=score,
                    matched=category_matches[category],
                )
        elif score >= 8:
            return ClassifyResult(
                doc_type=category,
                score=score,
                matched=category_matches[category],
            )

    best_category = max(
        category_scores,
        key=lambda category: category_scores[category],
    )

    best_score = category_scores[best_category]

    if best_score < 3:
        return ClassifyResult(
            doc_type="Unknown",
            score=best_score,
            matched=category_matches[best_category],
        )

    return ClassifyResult(
        doc_type=best_category,
        score=best_score,
        matched=category_matches[best_category],
    )
