"""
classifier/llm_mock.py
----------------------
Mocks the LLM classification call for ambiguous assets.

In production this would call the Anthropic API (or OpenAI) with a prompt
asking the model to classify the asset based on column names, table name,
and team context. The mock returns deterministic responses that mirror
realistic LLM output structure — same JSON schema, same confidence format.

To wire in a real LLM: replace `classify_with_llm()` with an actual
API call. Nothing else in the codebase needs to change.
"""

import json


# Deterministic mock responses keyed on table name keywords
# Simulates what an LLM would reason through for each asset type
_MOCK_RESPONSES = {
    "transaction":  {"classification": "Financial",    "sensitivity": "Confidential", "is_pii": True,  "confidence": 0.88, "reasoning": "Transaction records contain financial identifiers (acct_ref, txn_val) that qualify as personal financial data under GDPR Article 4."},
    "support":      {"classification": "Operational",  "sensitivity": "Confidential", "is_pii": True,  "confidence": 0.82, "reasoning": "Support tickets link user identifiers to issue descriptions which may contain disclosed personal information."},
    "session":      {"classification": "Behavioral",   "sensitivity": "Confidential", "is_pii": True,  "confidence": 0.79, "reasoning": "Session logs with IP addresses and device IDs constitute personal data under GDPR recital 30."},
    "clickstream":  {"classification": "Behavioral",   "sensitivity": "Internal",     "is_pii": True,  "confidence": 0.72, "reasoning": "Anonymized user IDs with behavioral patterns may allow re-identification; classify as Internal pending lineage review."},
    "churn":        {"classification": "Derived/ML",   "sensitivity": "Internal",     "is_pii": True,  "confidence": 0.75, "reasoning": "ML output linked to user_ref qualifies as profiling under GDPR Article 22; requires disclosure."},
    "vendor":       {"classification": "Business",     "sensitivity": "Confidential", "is_pii": True,  "confidence": 0.80, "reasoning": "Vendor contact details (name, email) constitute personal data of natural persons."},
    "location":     {"classification": "Location",     "sensitivity": "Confidential", "is_pii": True,  "confidence": 0.85, "reasoning": "Precise geolocation (lat/lng) is sensitive personal data under GDPR and may reveal home/work address."},
    "referral":     {"classification": "Marketing",    "sensitivity": "Confidential", "is_pii": True,  "confidence": 0.83, "reasoning": "Referrer and referee email addresses are direct personal identifiers."},
    "order":        {"classification": "Transactional","sensitivity": "Confidential", "is_pii": True,  "confidence": 0.86, "reasoning": "Shipping and billing addresses linked to customer IDs constitute personal data."},
    "default":      {"classification": "Unclassified", "sensitivity": "Internal",     "is_pii": False, "confidence": 0.55, "reasoning": "Insufficient column signal to determine sensitivity. Manual curator review recommended."},
}


def _build_prompt(asset: dict) -> str:
    """
    Constructs the prompt that would be sent to a real LLM.
    Included here so the interview answer is complete — you can show
    exactly what you'd send to Claude/GPT.
    """
    return f"""You are a data governance classifier. Classify the following data asset.

Asset name: {asset.get('asset_name')}
Table name: {asset.get('table_name')}
Columns: {asset.get('column_names')}
Team: {asset.get('team')}

Respond ONLY with a JSON object:
{{
  "classification": "<category>",
  "sensitivity": "Public | Internal | Confidential | Restricted",
  "is_pii": true | false,
  "confidence": <0.0-1.0>,
  "reasoning": "<one sentence>"
}}"""


def classify_with_llm(asset: dict) -> dict:
    """
    Mock LLM classification. Returns deterministic output based on
    table name keywords — same structure a real API call would return.

    Args:
        asset: dict with keys asset_name, table_name, column_names, team

    Returns:
        dict with classification result + method tag
    """
    table = asset.get("table_name", "").lower()

    # Match on table name keywords
    result = None
    for keyword, response in _MOCK_RESPONSES.items():
        if keyword in table:
            result = response.copy()
            break

    if result is None:
        result = _MOCK_RESPONSES["default"].copy()

    result["method"] = "llm_mock"
    result["prompt_used"] = _build_prompt(asset)  # for transparency in output

    print(f"  [LLM mock] '{asset.get('asset_name')}' → {result['sensitivity']} "
          f"(confidence: {result['confidence']:.0%})")

    return result
