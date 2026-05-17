"""
classifier/classifier.py
------------------------
Main classification engine.

Two-pass strategy:
  Pass 1 — Rule-based: regex patterns on column names. Fast, deterministic.
            If confidence >= threshold, auto-tag. No LLM needed.
  Pass 2 — LLM: for assets the rule engine couldn't resolve with confidence.
            In production: Anthropic/OpenAI API. Here: deterministic mock.

Output: classified_assets.json with full audit trail per asset.
"""

import csv
import json
import os
from datetime import datetime, timezone

from classifier.rules import score_columns, CONFIDENCE_THRESHOLD
from classifier.llm_mock import classify_with_llm


OUTPUT_PATH = "data/classified_assets.json"


def load_catalog(path: str = "data/mock_catalog.csv") -> list[dict]:
    """Load the mock data catalog. Skips already-tagged assets."""
    assets = []
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Strip whitespace from all fields
            clean = {k.strip(): v.strip() for k, v in row.items()}
            assets.append(clean)
    return assets


def classify_asset(asset: dict) -> dict:
    """
    Run a single asset through the two-pass classification pipeline.
    Returns the asset dict enriched with classification results.
    """
    asset_id = asset.get("asset_id")
    asset_name = asset.get("asset_name")
    columns = asset.get("column_names", "")

    # Skip if already tagged
    if asset.get("tagged", "").lower() == "true":
        print(f"  [skip] '{asset_name}' already tagged — {asset.get('sensitivity')}")
        return {**asset, "action": "skipped", "method": "pre_tagged"}

    print(f"\n→ Classifying: [{asset_id}] {asset_name}")

    # Pass 1: Rule-based
    rule_result = score_columns(columns)

    if rule_result["confidence"] >= CONFIDENCE_THRESHOLD:
        print(f"  [rule] matched '{rule_result['matched_column']}' → "
              f"{rule_result['sensitivity']} (confidence: {rule_result['confidence']:.0%})")
        classification_result = rule_result
        action = "auto_tagged"
    else:
        # Pass 2: LLM (mock)
        print(f"  [rule] low confidence ({rule_result['confidence']:.0%}) → escalating to LLM")
        classification_result = classify_with_llm(asset)

        if classification_result["confidence"] >= CONFIDENCE_THRESHOLD:
            action = "auto_tagged"
        else:
            action = "needs_review"
            print(f"  [flag] LLM confidence below threshold — queued for curator review")

    # Build enriched output record
    return {
        **asset,
        "classification":      classification_result.get("classification") or _infer_classification(classification_result),
        "sensitivity":         classification_result.get("sensitivity"),
        "is_pii":              classification_result.get("is_pii", False),
        "confidence":          round(classification_result.get("confidence", 0.0), 3),
        "matched_column":      classification_result.get("matched_column"),
        "classification_method": classification_result.get("method"),
        "reasoning":           classification_result.get("reasoning", ""),
        "action":              action,
        "tagged":              "true" if action == "auto_tagged" else "false",
        "classified_at":       datetime.now(timezone.utc).isoformat(),
    }


def _infer_classification(result: dict) -> str:
    """Derive a classification label from sensitivity if not set."""
    sensitivity_map = {
        "Restricted":    "PII — Restricted",
        "Confidential":  "PII — Confidential",
        "Internal":      "Internal",
        "Public":        "Non-PII",
        "Unknown":       "Unclassified",
    }
    return sensitivity_map.get(result.get("sensitivity", "Unknown"), "Unclassified")


def run_classifier(catalog_path: str = "data/mock_catalog.csv") -> dict:
    """
    Full classification run across all assets in the catalog.
    Returns summary stats + writes output JSON.
    """
    print("=" * 60)
    print("GOVERNANCE AUTOMATION SUITE — Asset Classifier")
    print(f"Run started: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    print("=" * 60)

    assets = load_catalog(catalog_path)
    results = []
    stats = {
        "total": len(assets),
        "auto_tagged": 0,
        "needs_review": 0,
        "skipped": 0,
        "pii_found": 0,
    }

    for asset in assets:
        result = classify_asset(asset)
        results.append(result)

        action = result.get("action")
        if action == "auto_tagged":   stats["auto_tagged"] += 1
        elif action == "needs_review": stats["needs_review"] += 1
        elif action == "skipped":     stats["skipped"] += 1
        if result.get("is_pii"):      stats["pii_found"] += 1

    # Write output
    output = {
        "run_metadata": {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "catalog_path": catalog_path,
            "stats": stats,
        },
        "assets": results,
    }

    os.makedirs("data", exist_ok=True)
    with open(OUTPUT_PATH, "w") as f:
        json.dump(output, f, indent=2)

    print("\n" + "=" * 60)
    print("CLASSIFICATION COMPLETE")
    print(f"  Total assets:    {stats['total']}")
    print(f"  Auto-tagged:     {stats['auto_tagged']}")
    print(f"  Needs review:    {stats['needs_review']}")
    print(f"  Pre-tagged:      {stats['skipped']}")
    print(f"  PII detected:    {stats['pii_found']}")
    print(f"  Output:          {OUTPUT_PATH}")
    print("=" * 60)

    return output
