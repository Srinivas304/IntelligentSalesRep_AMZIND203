import pandas as pd
import streamlit as st

from sales_dashboard.common import (
    init_page,
    load_filtered_calls,
    render_role_hint,
    score_bar,
    section_header,
)

init_page(
    page_title="Call Intelligence",
    caption="Sequential pipeline: Transcription → CRM Automation → Opportunity Spotting → Email Generation → Sales Coach",
)

calls_df, role = load_filtered_calls()
render_role_hint(role)

if calls_df.empty:
    st.warning("No call records available yet. Trigger a call from Demo Control Center.")
    st.stop()


def _step_header(done: bool, step: str, title: str, subtitle: str) -> None:
    icon  = "✅" if done else "⏳"
    color = "#43A047" if done else "#90A4AE"
    st.markdown(
        f'<div style="display:flex;align-items:center;gap:12px;border-left:5px solid {color};'
        f'padding:8px 14px;border-radius:0 8px 8px 0;background:rgba(15,76,129,.04);margin-bottom:8px;">'
        f'<span style="font-size:1.4rem;">{icon}</span>'
        f'<div><div style="font-size:.72rem;color:#7A90A8;font-weight:700;text-transform:uppercase;'
        f'letter-spacing:.05em;">{step}</div>'
        f'<div style="font-size:1.0rem;font-weight:700;color:#0B1F3A;">{title}</div>'
        f'<div style="font-size:.78rem;color:#7A90A8;">{subtitle}</div></div></div>',
        unsafe_allow_html=True,
    )


def _stage_badge(check: bool) -> str:
    return "\u2705" if check else "\u23f3"


def render_pipeline_steps(row: pd.Series) -> None:
    transcript    = str(row.get("Transcript", "")).strip()
    prospect      = str(row.get("Prospect_Name", "")).strip()
    upsell        = bool(row.get("Upsell_Detected", False))
    email         = str(row.get("Email_Draft", "")).strip()
    coach_score   = int(row.get("Coach_Score", 0))
    recording_url = str(row.get("Recording_URL", "")).strip()

    # ── Step 1: Call Transcription ───────────────────────────────────
    with st.container(border=True):
        _step_header(bool(transcript), "Step 1", "📞 Call Transcription",
                     "Real-time audio-to-text transcription of the sales call.")
        if transcript:
            st.markdown(
                f'<div style="background:#F7FAFF;border-radius:10px;padding:14px;font-size:.88rem;'
                f'line-height:1.6;max-height:160px;overflow-y:auto;margin-top:8px;">{transcript}</div>',
                unsafe_allow_html=True,
            )
            if recording_url:
                st.audio(recording_url)
        else:
            st.caption("Transcript not yet available for this call.")

    # ── Step 2: CRM Automation ───────────────────────────────────────
    crm_ready = bool(prospect)
    with st.container(border=True):
        _step_header(crm_ready, "Step 2", "🗂️ CRM Automation",
                     "Key fields extracted from transcript and synced to Airtable.")
        if crm_ready:
            c1, c2, c3 = st.columns(3)
            c1.metric("Prospect",       prospect)
            c2.metric("Call ID",        str(row.get("Call_ID", "")))
            c3.metric("Pipeline Stage", str(row.get("Pipeline_Stage", "")))
        else:
            st.caption("CRM fields not yet populated.")

    # ── Step 3: Opportunity Spotting ─────────────────────────────────
    with st.container(border=True):
        _step_header(True, "Step 3", "💰 Opportunity Spotting",
                     "AI analysis of buying signals and upsell / cross-sell opportunities.")
        if upsell:
            st.markdown(
                '<div style="background:#E8F5E9;border-left:4px solid #43A047;border-radius:0 10px 10px 0;'
                'padding:12px 18px;font-weight:600;color:#2E7D32;">💰 Upsell / Cross-sell Opportunity Detected '
                '&mdash; Follow up with a targeted offer.</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div style="background:#F5F5F5;border-radius:10px;padding:10px 16px;'
                'color:#777;font-size:.88rem;">No upsell opportunity flagged on this call.</div>',
                unsafe_allow_html=True,
            )

    # ── Step 4: Email Generation ─────────────────────────────────────
    with st.container(border=True):
        _step_header(bool(email), "Step 4", "✉️ Email Generation",
                     "Personalized follow-up email drafted automatically from call content.")
        if email:
            st.markdown(
                f'<div style="background:#F0FDF4;border-radius:10px;padding:16px;font-size:.88rem;'
                f'line-height:1.65;max-height:200px;overflow-y:auto;margin-top:8px;'
                f'font-family:monospace;white-space:pre-wrap;">{email}</div>',
                unsafe_allow_html=True,
            )
        else:
            st.caption("Email draft not yet generated for this call.")

    # ── Step 5: Sales Coach ──────────────────────────────────────────
    with st.container(border=True):
        _step_header(coach_score > 0, "Step 5", "🏆 Sales Coach Feedback",
                     "AI scoring of rep performance: discovery, opportunity identification, and close.")
        if coach_score > 0:
            sc_col, fb_col = st.columns([2, 5])
            with sc_col:
                score_color = "#43A047" if coach_score >= 8 else ("#FB8C00" if coach_score >= 5 else "#E53935")
                st.markdown(
                    f'<div style="text-align:center;background:{score_color}18;border-radius:14px;'
                    f'padding:18px 10px;">'
                    f'<div style="font-size:2.4rem;font-weight:800;color:{score_color};">{coach_score}</div>'
                    f'<div style="font-size:.78rem;color:#7A90A8;font-weight:600;">out of 10</div>'
                    f'{score_bar(coach_score)}</div>',
                    unsafe_allow_html=True,
                )
            with fb_col:
                if coach_score >= 8:
                    st.success(f"🏆 **Strong performance ({coach_score}/10)** — Excellent discovery, clear opportunity identification, professional close.")
                elif coach_score >= 6:
                    st.warning(f"⚡ **Good performance ({coach_score}/10)** — Solid call. Improve upsell flagging and closing warmth.")
                elif coach_score >= 4:
                    st.warning(f"💡 **Moderate performance ({coach_score}/10)** — Ask more open-ended discovery questions.")
                else:
                    st.error(f"❌ **Needs improvement ({coach_score}/10)** — Focus on active listening and structured qualification.")
        else:
            st.caption("Coach score not yet available for this call.")


# ── Role-specific coaching header ────────────────────────────────────────────
if role == "Sales Manager":
    section_header("👔", "Team Coaching Snapshot")
    team_view = (
        calls_df.groupby("Prospect_Name", as_index=False)
        .agg(Calls=("Call_ID", "count"), Avg_Coach_Score=("Coach_Score", "mean"), Upsells=("Upsell_Detected", "sum"))
        .sort_values(by=["Avg_Coach_Score", "Upsells"], ascending=[False, False])
    )
    team_view["Avg_Coach_Score"] = team_view["Avg_Coach_Score"].round(1)
    st.dataframe(
        team_view,
        column_config={
            "Avg_Coach_Score": st.column_config.ProgressColumn("🏆 Avg Score", min_value=0, max_value=10),
            "Upsells":         st.column_config.NumberColumn("💰 Upsells"),
        },
        use_container_width=True, hide_index=True,
    )
else:
    below_8 = calls_df[calls_df["Coach_Score"] < 8]
    if below_8.empty:
        st.markdown(
            '<div style="background:#E8F5E9;border-left:4px solid #43A047;border-radius:0 10px 10px 0;'
            'padding:12px 18px;">✅ <strong>All recent calls scoring 8+.</strong> Great work!</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f'<div style="background:#FFF8E1;border-left:4px solid #FB8C00;border-radius:0 10px 10px 0;'
            f'padding:12px 18px;">⚡ <strong>{len(below_8)} call(s)</strong> below score 8 — review pipeline steps below.</div>',
            unsafe_allow_html=True,
        )

st.markdown("<br>", unsafe_allow_html=True)
section_header("🔄", "Per-Call Sequential Pipeline")

for idx, row in calls_df.iterrows():
    prospect = str(row.get("Prospect_Name", "Unknown Prospect"))
    call_id  = str(row.get("Call_ID", f"call-{idx + 1}"))
    stage    = str(row.get("Pipeline_Stage", "Received"))
    score    = int(row.get("Coach_Score", 0))
    label = (
        f"👤 {prospect}  │  {call_id}  │  {stage}  │  Score: {score}/10"
        if score else f"👤 {prospect}  │  {call_id}  │  {stage}"
    )
    with st.expander(label, expanded=(idx == calls_df.index[0])):
        render_pipeline_steps(row)
