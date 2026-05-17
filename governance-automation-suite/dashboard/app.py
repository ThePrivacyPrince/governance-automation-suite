import json
import os
import streamlit as st
import pandas as pd
from datetime import datetime

st.set_page_config(page_title="Governance Dashboard", page_icon="🛡️", layout="wide")

CLASSIFIED_PATH = "data/classified_assets.json"
ESCALATION_PATH = "data/escalation_log.json"

SENSITIVITY_COLORS = {
    "Restricted": "🔴", "Confidential": "🟠",
    "Internal": "🟡", "Public": "🟢", "Unknown": "⚪",
}

@st.cache_data(ttl=300)
def load_data():
    if not os.path.exists(CLASSIFIED_PATH):
        return None, None
    with open(CLASSIFIED_PATH) as f:
        classified = json.load(f)
    escalation = None
    if os.path.exists(ESCALATION_PATH):
        with open(ESCALATION_PATH) as f:
            escalation = json.load(f)
    return classified, escalation

def main():
    st.title("🛡️ Data Governance Compliance Dashboard")
    st.caption(f"Last refreshed: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")

    classified, escalation = load_data()
    if classified is None:
        st.error("No data found. Run python3 pipeline.py first.")
        return

    assets = classified.get("assets", [])
    run_stats = classified.get("run_metadata", {}).get("stats", {})
    df = pd.DataFrame(assets)

    st.subheader("Overview")
    c1, c2, c3, c4, c5 = st.columns(5)
    total = run_stats.get("total", len(df))
    auto_tagged = run_stats.get("auto_tagged", 0)
    needs_review = run_stats.get("needs_review", 0)
    pii_count = run_stats.get("pii_found", 0)
    pct = round((auto_tagged / total * 100) if total else 0, 1)
    c1.metric("Total Assets", total)
    c2.metric("Auto-tagged", auto_tagged, delta=f"{pct}% compliant")
    c3.metric("Needs Review", needs_review, delta_color="inverse")
    c4.metric("PII Detected", pii_count)
    c5.metric("Coverage", f"{pct}%")

    st.divider()
    col_a, col_b = st.columns(2)

    with col_a:
        st.subheader("Sensitivity distribution")
        if "sensitivity" in df.columns:
            sens = df["sensitivity"].value_counts().reset_index()
            sens.columns = ["Sensitivity", "Count"]
            st.bar_chart(sens.set_index("Sensitivity"))

    with col_b:
        st.subheader("Assets by team")
        if "team" in df.columns:
            teams = df["team"].value_counts().reset_index()
            teams.columns = ["Team", "Assets"]
            st.bar_chart(teams.set_index("Team"))

    st.divider()

    if escalation:
        st.subheader("Escalation status")
        es = escalation.get("run_metadata", {}).get("stats", {})
        e1, e2, e3, e4 = st.columns(4)
        e1.metric("Tier 1 alerts", es.get("tier1_alerts", 0))
        e2.metric("Tier 2 escalated", es.get("tier2_alerts", 0))
        e3.metric("Tier 3 risks", es.get("tier3_alerts", 0), delta_color="inverse")
        e4.metric("Risks logged", es.get("compliance_risks_flagged", 0), delta_color="inverse")
        esc_df = pd.DataFrame(escalation.get("escalations", []))
        if not esc_df.empty and "is_risk" in esc_df.columns:
            risks = esc_df[esc_df["is_risk"] == True]
            if not risks.empty:
                st.markdown("**🚨 Active compliance risks**")
                st.dataframe(risks[["asset_name", "team", "sensitivity", "days_open"]], use_container_width=True)
        st.divider()

    st.subheader("Asset registry")
    f1, f2, f3 = st.columns(3)
    with f1:
        team_filter = st.multiselect("Team", sorted(df["team"].dropna().unique()) if "team" in df.columns else [])
    with f2:
        sens_filter = st.multiselect("Sensitivity", sorted(df["sensitivity"].dropna().unique()) if "sensitivity" in df.columns else [])
    with f3:
        action_filter = st.multiselect("Status", sorted(df["action"].dropna().unique()) if "action" in df.columns else [])

    filtered = df.copy()
    if team_filter:   filtered = filtered[filtered["team"].isin(team_filter)]
    if sens_filter:   filtered = filtered[filtered["sensitivity"].isin(sens_filter)]
    if action_filter: filtered = filtered[filtered["action"].isin(action_filter)]

    display_cols = [c for c in ["asset_id","asset_name","team","sensitivity","is_pii","confidence","action","classification_method"] if c in filtered.columns]
    st.dataframe(filtered[display_cols], use_container_width=True, hide_index=True)
    st.caption(f"{len(filtered)} of {len(df)} assets shown")

if __name__ == "__main__":
    main()