"""
gdpr/erasure_workflow.py
------------------------
Automated GDPR Right to Erasure pipeline (Article 17).

When a data subject submits a deletion request:
  1. Intake the request, start 30-day SLA clock
  2. Search the classified asset catalog for all records tied to subject ID
  3. Generate a deletion manifest: what to delete, what to retain (+ legal basis)
  4. Simulate deletion execution with per-system strategy
  5. Write audit log as compliance evidence

In production: step 4 would call real system APIs (database DELETE,
data warehouse anonymization, backup exclusion flag, etc.)
"""

import json
import os
from datetime import datetime, timezone, timedelta

CLASSIFIED_PATH = "data/classified_assets.json"
ERASURE_LOG     = "data/erasure_log.json"

# Legal retention bases — assets matching these cannot be deleted
RETENTION_RULES = {
    "finance":     {"basis": "Legal obligation", "detail": "Financial records retained 7 years under SOX / IRS regulations."},
    "compliance":  {"basis": "Legal obligation", "detail": "KYC/AML records retained 5 years under BSA requirements."},
    "security":    {"basis": "Legitimate interest", "detail": "Access logs retained 90 days for security incident investigation."},
    "hr":          {"basis": "Legal obligation", "detail": "Employment records retained per state labor law requirements."},
}

# Deletion strategy by asset type
DELETION_STRATEGIES = {
    "Restricted":   "hard_delete",       # DELETE from source + all replicas
    "Confidential": "anonymize",          # NULL or tokenize PII fields
    "Internal":     "anonymize",
    "Public":       "no_action_required", # not PII, no deletion needed
}


def run_erasure_request(subject_id: str, subject_email: str = None) -> dict:
    """
    Execute end-to-end erasure workflow for a single data subject.

    Args:
        subject_id:    The subject's user/customer ID
        subject_email: Optional email for cross-reference

    Returns:
        Erasure manifest dict with full audit trail
    """
    print("\n" + "=" * 60)
    print("GDPR RIGHT TO ERASURE — Article 17 Workflow")
    print(f"Subject ID: {subject_id} | Email: {subject_email or 'not provided'}")
    sla_deadline = datetime.now(timezone.utc) + timedelta(days=30)
    print(f"SLA deadline: {sla_deadline.strftime('%Y-%m-%d')} (30 days)")
    print("=" * 60)

    if not os.path.exists(CLASSIFIED_PATH):
        print("  [error] Catalog not found. Run classifier first.")
        return {}

    with open(CLASSIFIED_PATH) as f:
        catalog = json.load(f)

    assets = catalog.get("assets", [])
    to_delete   = []
    to_retain   = []
    no_action   = []

    print(f"\n  Scanning {len(assets)} catalog assets for subject data...\n")

    for asset in assets:
        is_pii = asset.get("is_pii", False)
        team   = asset.get("team", "")
        sens   = asset.get("sensitivity", "Public")

        if not is_pii:
            no_action.append({
                "asset_id":   asset.get("asset_id"),
                "asset_name": asset.get("asset_name"),
                "reason":     "Non-PII asset — no subject data"
            })
            continue

        # Check retention rules
        if team in RETENTION_RULES:
            rule = RETENTION_RULES[team]
            to_retain.append({
                "asset_id":      asset.get("asset_id"),
                "asset_name":    asset.get("asset_name"),
                "team":          team,
                "sensitivity":   sens,
                "retention_basis": rule["basis"],
                "retention_detail": rule["detail"],
            })
            print(f"  [retain] {asset.get('asset_name')} — {rule['basis']}")
        else:
            strategy = DELETION_STRATEGIES.get(sens, "anonymize")
            to_delete.append({
                "asset_id":   asset.get("asset_id"),
                "asset_name": asset.get("asset_name"),
                "team":       team,
                "sensitivity": sens,
                "strategy":   strategy,
                "status":     _simulate_deletion(asset, strategy, subject_id),
            })

    # Build manifest
    manifest = {
        "request_metadata": {
            "subject_id":    subject_id,
            "subject_email": subject_email,
            "requested_at":  datetime.now(timezone.utc).isoformat(),
            "sla_deadline":  sla_deadline.isoformat(),
            "status":        "completed",
        },
        "summary": {
            "assets_scanned":  len(assets),
            "assets_deleted":  len([d for d in to_delete if d["status"] == "success"]),
            "assets_retained": len(to_retain),
            "assets_no_action": len(no_action),
        },
        "deletion_manifest": to_delete,
        "retention_manifest": to_retain,
        "no_action":          no_action,
    }

    os.makedirs("data", exist_ok=True)
    with open(ERASURE_LOG, "w") as f:
        json.dump(manifest, f, indent=2)

    print("\n" + "=" * 60)
    print("ERASURE WORKFLOW COMPLETE")
    print(f"  Assets scanned:   {manifest['summary']['assets_scanned']}")
    print(f"  Records deleted:  {manifest['summary']['assets_deleted']}")
    print(f"  Records retained: {manifest['summary']['assets_retained']} (with legal basis)")
    print(f"  No action needed: {manifest['summary']['assets_no_action']}")
    print(f"  Audit log:        {ERASURE_LOG}")
    print(f"  SLA deadline:     {sla_deadline.strftime('%Y-%m-%d')}")
    print("=" * 60)

    return manifest


def _simulate_deletion(asset: dict, strategy: str, subject_id: str) -> str:
    """
    Simulate the deletion step. In production this would call
    the system-specific API (database, warehouse, object storage).
    """
    name = asset.get("asset_name", "")
    if strategy == "hard_delete":
        print(f"  [delete] {name} — hard delete for subject '{subject_id}' ✓")
    elif strategy == "anonymize":
        print(f"  [anonymize] {name} — PII fields nulled for subject '{subject_id}' ✓")
    else:
        print(f"  [skip] {name} — no action required")
        return "no_action"
    return "success"
