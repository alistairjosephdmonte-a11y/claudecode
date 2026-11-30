"""Lead dashboard. Run: python main.py dashboard   (needs requirements-dashboard.txt)"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.database import db  # noqa: E402
from src.reporting.reports import EXPORT_FIELDS  # noqa: E402
from src.timeutil import age_hours, recency_label  # noqa: E402

st.set_page_config(page_title="AI Ad Intent Radar", layout="wide")

VIEWS = {
    "Today's opportunities": "discovered_at >= datetime('now','-1 day') AND priority IN ('HOT','HIGH PRIORITY','QUALIFIED')",
    "Hot leads": "priority = 'HOT' AND status NOT IN ('Won','Lost','Archived','Rejected')",
    "Agency partnerships": "buyer_type = 'agency' AND priority IN ('HOT','HIGH PRIORITY','QUALIFIED')",
    "Direct brand opportunities": "buyer_type = 'brand' AND priority IN ('HOT','HIGH PRIORITY','QUALIFIED')",
    "Leads with disclosed budgets": "budget_text IS NOT NULL",
    "Outreach approval queue": "outreach_status = 'awaiting_approval' AND status IN ('Qualified','Discovered')",
    "Active conversations": "status IN ('Contacted','Replied','Meeting Booked','Negotiation')",
    "Proposals sent": "status = 'Proposal Sent'",
    "Won opportunities": "status = 'Won'",
    "Lost opportunities": "status = 'Lost'",
    "Archived opportunities": "status IN ('Archived','Rejected')",
    "All leads": "1=1",
}


@st.cache_data(ttl=30)
def load(where: str) -> pd.DataFrame:
    with db.session() as conn:
        rows = conn.execute(f"SELECT * FROM leads WHERE excluded = 0 AND {where} ORDER BY score DESC").fetchall()
    df = pd.DataFrame([dict(r) for r in rows])
    if not df.empty:
        df["age_hours"] = df["published_at"].map(age_hours).round(1)
        df["recency"] = df["age_hours"].map(recency_label)
    return df


st.title("AI Advertising Buyer Intent Radar")
view = st.sidebar.radio("View", list(VIEWS), index=0)
df = load(VIEWS[view])

st.sidebar.header("Filters")
if not df.empty:
    def multi(label, col):
        options = sorted(df[col].fillna("unknown").unique())
        chosen = st.sidebar.multiselect(label, options)
        return df[col].fillna("unknown").isin(chosen) if chosen else pd.Series(True, index=df.index)

    mask = (multi("Platform", "platform") & multi("Geography", "country") & multi("Industry", "industry")
            & multi("Service requirement", "service_category") & multi("Lead status", "status")
            & multi("Contact availability", "contact_status") & multi("Recency", "recency"))
    lo, hi = st.sidebar.slider("Lead score", 0, 100, (0, 100))
    mask &= df["score"].between(lo, hi)
    if st.sidebar.checkbox("Budget disclosed only"):
        mask &= df["budget_text"].notna()
    min_budget = st.sidebar.number_input("Minimum budget (as written, any currency)", min_value=0, value=0, step=500)
    if min_budget:
        mask &= df["budget_amount"].fillna(0) >= min_budget
    df = df[mask]

st.subheader(f"{view} ({len(df)})")
if df.empty:
    st.info("No leads in this view. Zero means zero: nothing is filled in.")
else:
    st.dataframe(
        df[["lead_id", "score", "priority", "recency", "platform", "source", "title", "budget_text", "deadline",
            "country", "service_category", "buyer_type", "status", "contact_status", "url"]],
        use_container_width=True, hide_index=True,
        column_config={"url": st.column_config.LinkColumn("Source link")})
    st.download_button("Export this view as CSV", df.reindex(columns=EXPORT_FIELDS).to_csv(index=False),
                       file_name=f"leads_{view.lower().replace(' ', '_')}.csv", mime="text/csv")

    st.divider()
    st.subheader("Lead details and status")
    lead_id = st.selectbox("Lead", df["lead_id"].tolist(),
                           format_func=lambda i: f"{i} - {df.set_index('lead_id').loc[i, 'title'][:80]}")
    lead = df.set_index("lead_id").loc[lead_id]
    left, right = st.columns(2)
    with left:
        st.markdown(f"**Score:** {lead['score']} ({lead['priority']}) - {lead['score_breakdown']}")
        st.markdown(f"**Published:** {lead['published_at']} UTC ({lead['recency']})")
        st.markdown(f"**Requirement:** {lead['requirement'] or '-'}")
        st.markdown(f"**Summary:** {lead['summary']}")
        st.markdown(f"**Budget:** {lead['budget_text'] or 'not disclosed'} · **Deadline:** {lead['deadline'] or '-'}")
        st.markdown(f"**Contact:** {lead['contact_method']} ({lead['contact_status']})")
        st.markdown(f"**Portfolio / direction:** {lead['portfolio_match']}")
        st.markdown(f"[Open original post]({lead['url']})")
        with st.expander("Original text (untrusted, shown as plain text)"):
            st.text(lead["body"])
    with right:
        with st.form("update"):
            draft = st.text_area("Outreach draft (never sent automatically)", lead["outreach_draft"] or "", height=180)
            status = st.selectbox("Status", db.PIPELINE, index=db.PIPELINE.index(lead["status"]))
            owner = st.text_input("Assigned owner", lead["owner"] or "")
            follow = st.text_input("Next follow-up date (YYYY-MM-DD)", lead["next_follow_up"] or "")
            outcome = st.text_input("Outcome", lead["outcome"] or "")
            value = st.number_input("Contract value (confirmed only)", min_value=0.0,
                                    value=float(lead["contract_value"] or 0.0))
            note = st.text_input("Note for the status history")
            if st.form_submit_button("Save"):
                with db.session() as conn:
                    db.update_lead(conn, lead_id, outreach_draft=draft or None, owner=owner or None,
                                   next_follow_up=follow or None, outcome=outcome or None,
                                   contract_value=value or None)
                    if status != lead["status"]:
                        db.set_status(conn, lead_id, status, note or None)
                st.cache_data.clear()
                st.success("Saved. Nothing was sent: send approved messages yourself via the recommended channel.")
