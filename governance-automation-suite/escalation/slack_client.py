"""
escalation/slack_client.py
--------------------------
Sends Slack messages via Incoming Webhook.

If SLACK_WEBHOOK_URL is set in .env → sends real messages.
If not set → prints to console (mock mode). Zero code changes needed.

To get a real webhook:
  1. slack.com → create free workspace
  2. api.slack.com/apps → New App → From Scratch
  3. Incoming Webhooks → Activate → Add to Workspace → pick channel
  4. Copy webhook URL → add to .env as SLACK_WEBHOOK_URL
"""

import json
import os
import requests
from datetime import datetime


WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL")

SEVERITY_EMOJI = {
    "Restricted":   "🔴",
    "Confidential": "🟠",
    "Internal":     "🟡",
    "Public":       "🟢",
    "Unknown":      "⚪",
}


def _build_message(asset: dict, tier: int, manager_id: str = None) -> dict:
    """
    Builds a Slack Block Kit message payload.
    Tier 1 = direct owner DM. Tier 2 = manager escalation. Tier 3 = GRC channel.
    """
    asset_name = asset.get("asset_name", "Unknown Asset")
    owner_id = asset.get("owner_slack_id", "unknown")
    team = asset.get("team", "unknown")
    sensitivity = asset.get("sensitivity", "Unknown")
    emoji = SEVERITY_EMOJI.get(sensitivity, "⚪")
    asset_id = asset.get("asset_id", "")
    days_open = asset.get("days_unresolved", 0)

    tier_config = {
        1: {
            "header": f"{emoji} Governance alert — action required",
            "text":   f"<@{owner_id}> the asset *{asset_name}* (`{asset_id}`) is missing required classification tags.\n*Team:* {team} | *Sensitivity detected:* {sensitivity}\n*Deadline:* 48 hours",
            "button": "Mark as resolved",
        },
        2: {
            "header": f"{emoji} Escalation — asset unresolved after 48h",
            "text":   f"<@{owner_id}> has not resolved *{asset_name}* (`{asset_id}`).\n<@{manager_id or 'team-lead'}> — please follow up.\n*Days open:* {days_open} | *Sensitivity:* {sensitivity}",
            "button": "View asset details",
        },
        3: {
            "header": f"🚨 Compliance risk — asset unresolved after 5 days",
            "text":   f"*{asset_name}* (`{asset_id}`) has not been resolved after {days_open} days.\nThis has been logged as a compliance risk. GRC team review required.\n*Team:* {team} | *Sensitivity:* {sensitivity}",
            "button": "Open risk record",
        },
    }

    cfg = tier_config.get(tier, tier_config[1])

    return {
        "blocks": [
            {
                "type": "header",
                "text": {"type": "plain_text", "text": cfg["header"]}
            },
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": cfg["text"]}
            },
            {
                "type": "context",
                "elements": [{"type": "mrkdwn", "text": f"Governance Automation Suite · {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}"}]
            },
            {
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": cfg["button"]},
                        "action_id": f"resolve_asset_{asset_id}_tier{tier}"
                    }
                ]
            }
        ]
    }


def send_alert(asset: dict, tier: int = 1, manager_id: str = None) -> bool:
    """
    Send a Slack alert for a single asset at the specified escalation tier.

    Returns True if message sent (or mocked) successfully.
    """
    payload = _build_message(asset, tier, manager_id)
    asset_name = asset.get("asset_name", "?")

    if WEBHOOK_URL:
        try:
            response = requests.post(
                WEBHOOK_URL,
                data=json.dumps(payload),
                headers={"Content-Type": "application/json"},
                timeout=5
            )
            response.raise_for_status()
            print(f"  [slack] Tier {tier} alert sent for '{asset_name}' ✓")
            return True
        except requests.RequestException as e:
            print(f"  [slack] Failed to send alert for '{asset_name}': {e}")
            return False
    else:
        # Mock mode — print to console
        msg_text = payload["blocks"][1]["text"]["text"]
        print(f"\n  [slack mock] Tier {tier} alert → '{asset_name}'")
        print(f"  {msg_text[:120]}...")
        return True
