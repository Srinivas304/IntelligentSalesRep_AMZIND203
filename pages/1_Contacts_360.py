import streamlit as st

from sales_dashboard.common import (
    build_contacts_360,
    init_page,
    load_filtered_calls,
    priority_badge,
    render_role_hint,
    score_bar,
    section_header,
)

init_page(
    page_title="Contacts 360",
    caption="Contact-level account intelligence — priorities, latest interactions, and coaching context.",
)

calls_df, role = load_filtered_calls()
render_role_hint(role)

if calls_df.empty:
    st.warning("No call records available yet.")
    st.stop()

contacts_360 = build_contacts_360(calls_df)
if contacts_360.empty:
    st.warning("No contacts found after current filters.")
    st.stop()

# ── Contact Selector ───────────────────────────────────────────────────────
section_header("👤", "Select Contact")
selected_name = st.selectbox(
    "Choose a prospect",
    contacts_360["Prospect_Name"].tolist(),
    index=0,
    label_visibility="collapsed",
)
selected = contacts_360[contacts_360["Prospect_Name"] == selected_name].iloc[0]
priority   = str(selected["Priority"])
coach_best = int(selected["Best_Coach_Score"])
coach_avg  = float(selected["Avg_Coach_Score"])

# ── Contact Card ──────────────────────────────────────────────────────────
st.markdown(
    f"""
    <div style="background:linear-gradient(135deg,#0B1F3A,#1565C0);border-radius:16px;
                padding:24px 28px;margin-bottom:18px;color:#fff;">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;">
            <div>
                <div style="font-size:1.6rem;font-weight:800;">👤 {selected_name}</div>
                <div style="margin-top:6px;font-size:.85rem;opacity:.8;">Last Call ID: {selected['Last_Call_ID']}</div>
            </div>
            <div style="text-align:right;">
                {priority_badge(priority)}
            </div>
        </div>
        <div style="display:flex;gap:32px;margin-top:18px;">
            <div><div style="font-size:.72rem;opacity:.7;text-transform:uppercase;letter-spacing:.05em;">Total Calls</div>
                 <div style="font-size:1.6rem;font-weight:800;">{int(selected['Calls'])}</div></div>
            <div><div style="font-size:.72rem;opacity:.7;text-transform:uppercase;letter-spacing:.05em;">Upsells</div>
                 <div style="font-size:1.6rem;font-weight:800;">{int(selected['Upsells'])}</div></div>
            <div><div style="font-size:.72rem;opacity:.7;text-transform:uppercase;letter-spacing:.05em;">Avg Coach</div>
                 <div style="font-size:1.6rem;font-weight:800;">{coach_avg:.1f}</div></div>
            <div><div style="font-size:.72rem;opacity:.7;text-transform:uppercase;letter-spacing:.05em;">Best Score</div>
                 <div style="font-size:1.6rem;font-weight:800;">{coach_best}</div></div>
        </div>
        <div style="margin-top:12px;">
            <div style="font-size:.72rem;opacity:.7;margin-bottom:4px;">Best Coaching Score</div>
            {score_bar(coach_best)}
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ── Detail panels ──────────────────────────────────────────────────────────
left, right = st.columns(2, gap="medium")
with left:
    with st.container(border=True):
        section_header("📝", "Latest Transcript")
        transcript = selected["Latest_Transcript"] or ""
        if transcript:
            st.markdown(
                f'<div style="background:#F7FAFF;border-radius:10px;padding:14px;font-size:.88rem;'
                f'line-height:1.6;max-height:200px;overflow-y:auto;">{transcript}</div>',
                unsafe_allow_html=True,
            )
        else:
            st.caption("No transcript available.")

    with st.container(border=True):
        section_header("✉️", "Latest Email Draft")
        email = selected["Latest_Email_Draft"] or ""
        if email:
            st.markdown(
                f'<div style="background:#F0FDF4;border-radius:10px;padding:14px;font-size:.88rem;'
                f'line-height:1.6;max-height:200px;overflow-y:auto;">{email}</div>',
                unsafe_allow_html=True,
            )
        else:
            st.caption("No email draft available.")

with right:
    with st.container(border=True):
        section_header("🎵", "Call Recording")
        recording_url = str(selected["Latest_Recording_URL"]).strip()
        if recording_url:
            st.audio(recording_url)
        else:
            st.caption("No recording available.")

# ── Portfolio Snapshot ───────────────────────────────────────────────────────
section_header("🌍", "Portfolio Snapshot")
view_cols = ["Prospect_Name", "Priority", "Calls", "Upsells", "Avg_Coach_Score", "Best_Coach_Score", "Last_Call_ID"]
df_view = contacts_360[view_cols] if role == "Sales Manager" else (
    contacts_360[contacts_360["Priority"].isin(["High", "Medium"])][view_cols]
)
st.dataframe(
    df_view,
    column_config={
        "Priority":        st.column_config.TextColumn("🔴 Priority"),
        "Calls":           st.column_config.NumberColumn("📞 Calls"),
        "Upsells":         st.column_config.NumberColumn("💰 Upsells"),
        "Avg_Coach_Score": st.column_config.ProgressColumn("🏆 Avg Score", min_value=0, max_value=10),
        "Best_Coach_Score": st.column_config.NumberColumn("⭐ Best"),
    },
    use_container_width=True, hide_index=True,
)
