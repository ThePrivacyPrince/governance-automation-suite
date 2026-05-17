"""
pipeline.py
-----------
Main orchestrator for the Governance Automation Suite.

Usage:
  python pipeline.py                  # Run full pipeline
  python pipeline.py --classify       # Classification only
  python pipeline.py --escalate       # Escalation only
  python pipeline.py --erasure        # GDPR erasure demo
  python pipeline.py --all            # Full pipeline + erasure demo

The pipeline models a real governance automation workflow:
  1. Classify → scan all untagged assets, auto-tag or flag for review
  2. Escalate → alert owners, escalate overdue items, flag compliance risks
  3. Erasure  → process a sample GDPR right-to-erasure request
  4. Dashboard → launch Streamlit for live monitoring view
"""

import argparse
import sys
import os

# Ensure local imports work regardless of working directory
sys.path.insert(0, os.path.dirname(__file__))

from dotenv import load_dotenv
load_dotenv()


def run_full_pipeline(include_erasure: bool = False):
    print("\n╔══════════════════════════════════════════════════╗")
    print("║     GOVERNANCE AUTOMATION SUITE — Full Run       ║")
    print("╚══════════════════════════════════════════════════╝\n")

    # Step 1: Classify
    from classifier.classifier import run_classifier
    classification_output = run_classifier()

    # Step 2: Escalate
    from escalation.escalation_engine import run_escalation
    escalation_output = run_escalation()

    # Step 3 (optional): GDPR erasure demo
    if include_erasure:
        from gdpr.erasure_workflow import run_erasure_request
        run_erasure_request(subject_id="CUST-00142", subject_email="jane.doe@example.com")

    # Summary
    stats = classification_output.get("run_metadata", {}).get("stats", {})
    esc_stats = escalation_output.get("run_metadata", {}).get("stats", {})

    print("\n╔══════════════════════════════════════════════════╗")
    print("║                PIPELINE SUMMARY                   ║")
    print("╠══════════════════════════════════════════════════╣")
    print(f"║  Assets classified:     {stats.get('total', 0):<5}                    ║")
    print(f"║  Auto-tagged:           {stats.get('auto_tagged', 0):<5}                    ║")
    print(f"║  Queued for review:     {stats.get('needs_review', 0):<5}                    ║")
    print(f"║  PII assets detected:   {stats.get('pii_found', 0):<5}                    ║")
    print(f"║  Escalation alerts:     {esc_stats.get('total_unresolved', 0):<5}                    ║")
    print(f"║  Compliance risks:      {esc_stats.get('compliance_risks_flagged', 0):<5}                    ║")
    print("╠══════════════════════════════════════════════════╣")
    print("║  Next: streamlit run dashboard/app.py             ║")
    print("╚══════════════════════════════════════════════════╝\n")


def main():
    parser = argparse.ArgumentParser(description="Governance Automation Suite")
    parser.add_argument("--classify",  action="store_true", help="Run classifier only")
    parser.add_argument("--escalate",  action="store_true", help="Run escalation only")
    parser.add_argument("--erasure",   action="store_true", help="Run GDPR erasure demo")
    parser.add_argument("--all",       action="store_true", help="Full pipeline including erasure")
    args = parser.parse_args()

    if args.classify:
        from classifier.classifier import run_classifier
        run_classifier()
    elif args.escalate:
        from escalation.escalation_engine import run_escalation
        run_escalation()
    elif args.erasure:
        from gdpr.erasure_workflow import run_erasure_request
        run_erasure_request(subject_id="CUST-00142", subject_email="jane.doe@example.com")
    else:
        run_full_pipeline(include_erasure=args.all)


if __name__ == "__main__":
    main()
