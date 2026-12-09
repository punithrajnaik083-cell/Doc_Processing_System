
"""Supported document types and their required fields."""

DOCUMENT_TYPES = {
    "Tax Invoice": {
        "required_fields": [
            "doc_no",
            "doc_date",
            "vendor_name",
            "vendor_gstin",
            "total",
        ],
    },
    "Delivery Challan": {
        "required_fields": [
            "doc_no",
            "doc_date",
            "vendor_name",
            "buyer_name",
            "items",
        ],
    },
    "Purchase Order": {
        "required_fields": [
            "doc_no",
            "doc_date",
            "vendor_name",
            "buyer_name",
            "items",
        ],
    },
    "Receipt": {
        "required_fields": [
            "doc_no",
            "doc_date",
            "vendor_name",
            "total",
        ],
    },
    "Credit Note": {
        "required_fields": [
            "doc_no",
            "doc_date",
            "vendor_name",
            "total",
        ],
    },
    "Debit Note": {
        "required_fields": [
            "doc_no",
            "doc_date",
            "vendor_name",
            "total",
        ],
    },
    "Quotation": {
        "required_fields": [
            "doc_no",
            "doc_date",
            "vendor_name",
            "buyer_name",
            "items",
        ],
    },
    "Bank Statement": {
        "required_fields": [
            "account_holder",
            "transactions",
        ],
    },
    "Shipping Document": {
        "required_fields": [
            "tracking_number",
            "transporter",
        ],
    },
}


def get_required_fields(document_type: str) -> list[str]:
    """Return required fields for a supported document type."""
    document = DOCUMENT_TYPES.get(document_type)
    if not document:
        return []
    return document["required_fields"]


def is_supported_document(document_type: str) -> bool:
    """Check whether a document type is supported."""
    return document_type in DOCUMENT_TYPES
