"""
classifier/rules.py
-------------------
Rule-based PII detection — first pass before LLM.
High-confidence column name patterns that don't need AI to classify.
Strategy: regex match on column names, weighted scoring per pattern.
"""

import re

# Each rule: (pattern, sensitivity_label, confidence, pii_flag)
COLUMN_RULES = [
    # Direct PII — highest confidence
    (r"\b(ssn|social_security|tax_id|national_id|passport)\b",       "Restricted",    1.0, True),
    (r"\b(email|email_address|contact_email|recipient_email)\b",      "Confidential",  1.0, True),
    (r"\b(phone|phone_number|mobile|cell)\b",                         "Confidential",  1.0, True),
    (r"\b(date_of_birth|dob|birth_date|birthdate)\b",                 "Confidential",  1.0, True),
    (r"\b(first_name|last_name|full_name|given_name|surname)\b",      "Confidential",  0.95, True),
    (r"\b(address|street|billing_addr|shipping_addr|postal|zip)\b",   "Confidential",  0.95, True),
    (r"\b(credit_card|card_number|card_last4|cvv|pan)\b",             "Restricted",    1.0, True),
    (r"\b(password|passwd|secret|api_key|token)\b",                   "Restricted",    1.0, True),
    (r"\b(salary|compensation|income|wage)\b",                        "Restricted",    0.95, True),
    (r"\b(diagnosis|treatment|medication|health|patient|medical)\b",  "Restricted",    1.0, True),
    (r"\b(insurance|policy_number|member_id|beneficiary)\b",          "Confidential",  0.90, True),
    (r"\b(ip_address|ip_addr)\b",                                     "Confidential",  0.85, True),
    (r"\b(lat|lng|latitude|longitude|geo|location)\b",                "Confidential",  0.80, True),
    (r"\b(doc_number|document_id|kyc|verification)\b",                "Restricted",    0.90, True),

    # Indirect / quasi-identifiers — medium confidence
    (r"\b(user_id|customer_id|account_id|member_id)\b",              "Internal",      0.70, True),
    (r"\b(device_id|session_id)\b",                                   "Internal",      0.65, True),
    (r"\b(referrer|referral|referee)\b",                              "Internal",      0.60, True),

    # Clearly non-PII — high confidence negative
    (r"\b(product_id|item_id|sku|category|price)\b",                 "Public",        0.95, False),
    (r"\b(config|version|service_name|env|timestamp|status)\b",      "Public",        0.90, False),
    (r"\b(segment_name|audience_size|click|event_type|page_url)\b",  "Public",        0.85, False),
    (r"\b(order_id|txn_id|invoice_id|campaign_id)\b",                "Internal",      0.80, False),
]

CONFIDENCE_THRESHOLD = 0.75  # above this = auto-tag; below = send to LLM mock


def score_columns(column_string: str) -> dict:
    """
    Score a pipe-separated column name string against all rules.
    Returns the highest-confidence match across all columns.
    """
    columns = [c.strip().lower() for c in column_string.split("|")]
    best_match = {
        "sensitivity": None,
        "is_pii": False,
        "confidence": 0.0,
        "matched_column": None,
        "method": "rule"
    }

    for col in columns:
        for pattern, sensitivity, confidence, is_pii in COLUMN_RULES:
            if re.search(pattern, col, re.IGNORECASE):
                # Always escalate to the most sensitive finding
                if confidence > best_match["confidence"] or (
                    is_pii and not best_match["is_pii"]
                ):
                    best_match = {
                        "sensitivity": sensitivity,
                        "is_pii": is_pii,
                        "confidence": confidence,
                        "matched_column": col,
                        "method": "rule"
                    }

    # If nothing matched at all, mark as ambiguous for LLM pass
    if best_match["confidence"] == 0.0:
        best_match["sensitivity"] = "Unknown"
        best_match["confidence"] = 0.0
        best_match["method"] = "rule"

    return best_match
