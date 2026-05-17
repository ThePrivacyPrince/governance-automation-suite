"""
escalation/escalation_engine.py
--------------------------------
Tiered escalation workflow for unresolved governance issues.

Tier logic:
  Tier 1 (0–2 days):   Direct Slack DM to data owner
  Tier 2 (2–5 days):   Escalate to manager + shared team channel
  Tier 3 (5+ days):    Auto-flag as compliance risk, alert GRC channel

Reads from: data/classified_assets.json
Writes to:  data/escalation_log.json
"""

import json
import os
from datetime import datetime, timezone, timedelta
from escalation.slack_client import send_alert

CLASSIFIED_PATH  = "data/classified_assets.json"
ESCALATION_LOG   = "data/escalation_log.json"

# Simulated manager mapping (in production: pull from HRIS or Okta API)
MANAGER_MAP = {
    "U001": "MGR001",
    "U002": "MGR001",
    "U003": "MGR002",
    "U004": "MGR003",
    "U005": "MGR002",
    "U006": "MGR004",
    "U007": "MGR004",
    "U008": "MGR003",
    "U009": "MGR002",
}

# Simulated resolution state (in production: check catalog API)
# asset_id → days since first alert was sent
SIMULATED_OPEN_DAYS = {
    "A001": 1,   # Tier 1
    "A002": 3,   # Tier 2
    "A004": 6,   # Tier 3 — compliance risk
    "A005": 1,
    "A006": 4,   # Tier 2
    "A007": 0,
    "A009": 7,   # Tier 3
    "A011": 2,
    "A013": 1,
    "A014": 3,   # Tier 2
    "A015": 1,
    "A016": 5,   # Tier 3
    "A018": 0,
    "A019": 2,
    "A020": 1,
}


def _get_tier(days_open: int) -> int:
    if days_open >= 5:  return 3
    if days_open >= 2:  return 2
    return 1


def load_unresolved_assets(path: str = CLASSIFIED_PATH) -> list[dict]:
    """Load assets that need review or were auto-tagged but unconfirmed."""
    with open(path) as f:
        data = json.load(f)

    unresolved = []
    for asset in data.get("assets", []):
        if asset.get("action") in ("needs_review", "auto_tagged") and asset.get("tagged") != "true":
            unresolved.append(asset)
        elif asset.get("action") == "auto_tagged" and asset.get("sensitivity") in ("Restricted", "Confidential"):
            # High-sensitivity auto-tags still need owner confirmation
            unresolved.append(asset)

    return unresolved


def run_escalation() -> dict:
    """
    Run the full escalation pass. For each unresolved asset:
      - Determine how long it's been open (simulated here)
      - Compute escalation tier
      - Fire appropriate Slack alert
      - Log the action
    """
    print("\n" + "=" * 60)
    print("ESCALATION ENGINE — Processing unresolved assets")
    print(f"Run: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    print("=" * 60)

    if not os.path.exists(CLASSIFIED_PATH):
        print("  [error] No classified assets found. Run classifier first.")
        return {}

    unresolved = load_unresolved_assets()
    log_entries = []
    stats = {
        "total_unresolved": len(unresolved),
        "tier1_alerts": 0,
        "tier2_alerts": 0,
        "tier3_alerts": 0,
        "compliance_risks_flagged": 0,
    }

    print(f"\n  Found {len(unresolved)} assets requiring escalation\n")

    for asset in unresolved:
        asset_id   = asset.get("asset_id")
        days_open  = SIMULATED_OPEN_DAYS.get(asset_id, 0)
        tier       = _get_tier(days_open)
        owner_id   = asset.get("owner_slack_id")
        manager_id = MANAGER_MAP.get(owner_id)

        asset["days_unresolved"] = days_open

        print(f"  [{asset_id}] {asset.get('asset_name')} — {days_open}d open → Tier {tier}")

        success = send_alert(asset, tier=tier, manager_id=manager_id)

        # Track compliance risks
        is_risk = tier == 3
        if is_risk:
            stats["compliance_risks_flagged"] += 1

        stats[f"tier{tier}_alerts"] += 1

        log_entries.append({
            "asset_id":     asset_id,
            "asset_name":   asset.get("asset_name"),
            "team":         asset.get("team"),
            "sensitivity":  asset.get("sensitivity"),
            "days_open":    days_open,
            "tier":         tier,
            "owner_id":     owner_id,
            "manager_id":   manager_id,
            "alert_sent":   success,
            "is_risk":      is_risk,
            "timestamp":    datetime.now(timezone.utc).isoformat(),
        })

    # Write escalation log
    log_output = {
        "run_metadata": {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "stats": stats,
        },
        "escalations": log_entries,
    }

    with open(ESCALATION_LOG, "w") as f:
        json.dump(log_output, f, indent=2)

    print("\n" + "=" * 60)
    print("ESCALATION COMPLETE")
    print(f"  Tier 1 (owner alert):      {stats['tier1_alerts']}")
    print(f"  Tier 2 (manager escalated): {stats['tier2_alerts']}")
    print(f"  Tier 3 (compliance risk):  {stats['tier3_alerts']}")
    print(f"  Risks logged:              {stats['compliance_risks_flagged']}")
    print(f"  Output: {ESCALATION_LOG}")
    print("=" * 60)

    return log_output
