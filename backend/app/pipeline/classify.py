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
        RuleSignal(r"\btax\s+invoice\b", 6, "tax invoice"),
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
        RuleSignal(r"\breceipt\b", 4, "receipt"),
        RuleSignal(r"\bcash\s+memo\b", 4, "cash memo"),
        RuleSignal(r"\b(?:thank\s+you|visit\s+again)\b", 2, "thank you/visit again"),
        RuleSignal(r"\b(?:paid|payment\s+received|upi|cash)\b", 1, "paid/UPI/cash"),
        RuleSignal(r"\b(?:table|cashier|kot)\b", 1, "table/cashier/KOT"),
        RuleSignal(r"\bbill\s+no\b", 1, "bill no"),
    ],
    "Purchase Order": [
        RuleSignal(r"\bpurchase\s+order\b", 6, "purchase order"),
        RuleSignal(r"\bpo\s*(?:no|number|#)\b", 2, "PO no"),
        RuleSignal(r"\b(?:delivery\s+date|ship\s+to)\b", 1, "delivery date/ship to"),
    ],
    "Credit Note": [
        RuleSignal(r"\bcredit\s+note\b", 7, "credit note"),
    ],
    "Debit Note": [
        RuleSignal(r"\bdebit\s+note\b", 7, "debit note"),
    ],
    "Quotation": [
        RuleSignal(r"\b(?:quotation|quote|estimate|proforma)\b", 5, "quote/estimate"),
        RuleSignal(r"\bvalid\s*(?:till|until|for)\b", 2, "valid till/for"),
    ],
    "Bank Statement": [
        RuleSignal(r"\b(?:statement\s+of\s+account|account\s+statement|bank\s+statement)\b", 6, "bank statement"),
        RuleSignal(r"\b(?:opening\s+balance|closing\s+balance)\b", 3, "opening/closing balance"),
        RuleSignal(r"\bifsc\b", 1, "IFSC"),
        RuleSignal(r"\b(?:withdrawal|deposit)\b", 1, "withdrawal/deposit"),
    ],
    "Delivery Challan": [
        RuleSignal(r"\b(?:delivery\s+challan|challan)\b", 6, "delivery challan"),
    ],
}


def classify(text: str) -> ClassifyResult:
    """
    Score text against keyword signals and return winning document type.
    If best score < 3 -> 'Unknown'.
    If winner is 'Invoice' and 'tax invoice' matched -> 'Tax Invoice'.
    """
    if not text:
        return ClassifyResult(doc_type="Unknown", score=0, matched=[])

    lower_text = text.lower()
    category_scores: dict[str, int] = {}
    category_matches: dict[str, list[str]] = {}
    tax_invoice_matched = False

    for category, signals in CATEGORY_SIGNALS.items():
        score = 0
        matches = []
        for sig in signals:
            if re.search(sig.pattern, lower_text, re.IGNORECASE):
                score += sig.weight
                matches.append(sig.name)
                if category == "Tax Invoice" or sig.name == "tax invoice":
                    tax_invoice_matched = True

        category_scores[category] = score
        category_matches[category] = matches

    # Also check if "tax invoice" matched in Tax Invoice category
    if category_scores.get("Tax Invoice", 0) > 0:
        tax_invoice_matched = True

    # Find highest scoring category
    best_category = max(category_scores.keys(), key=lambda k: category_scores[k])
    best_score = category_scores[best_category]
    matched_signals = category_matches[best_category]

    if best_score < 3:
        return ClassifyResult(doc_type="Unknown", score=best_score, matched=matched_signals)

    # If the winner is "Invoice" and "tax invoice" matched -> "Tax Invoice"
    if best_category == "Invoice" and tax_invoice_matched:
        best_category = "Tax Invoice"
        # Combine matched signals
        combined = list(dict.fromkeys(category_matches.get("Tax Invoice", []) + matched_signals))
        return ClassifyResult(doc_type=best_category, score=best_score + category_scores.get("Tax Invoice", 0), matched=combined)

    return ClassifyResult(doc_type=best_category, score=best_score, matched=matched_signals)
