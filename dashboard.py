import streamlit as st

from sales_dashboard.common import (
    init_page,
    load_filtered_calls,
    render_role_hint,
    score_bar,
    section_header,
)

init_page(
    page_title="Executive Overview",
    caption="Role-based performance lens — pipeline health, coaching outcomes, and revenue signals.",
)

calls_df, role = load_filtered_calls()
render_role_hint(role)

if calls_df.empty:
    st.markdown(
        '<div style="background:#FFF3E0;border-left:4px solid #FF9800;border-radius:0 10px 10px 0;'
        'padding:14px 18px;margin:12px 0;">'
        '⚠️ <strong>No call records yet.</strong> Go to <em>Demo Control Center</em> to trigger a test event.</div>',
        unsafe_allow_html=True,
    )
    st.stop()

total_calls  = int(len(calls_df))
upsells      = int(calls_df["Upsell_Detected"].sum())
upsell_rate  = (upsells / total_calls * 100) if total_calls else 0.0
avg_score    = float(calls_df["Coach_Score"].mean()) if total_calls else 0.0
emails_ready = int(calls_df["Email_Draft"].str.strip().ne("").sum())

# ── KPI Row ──────────────────────────────────────────────────────────
section_header("📊", "Key Performance Indicators")
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("📞 Total Calls",        total_calls)
k2.metric("💰 Upsell Opps",        upsells)
k3.metric("📈 Upsell Rate",         f"{upsell_rate:.1f}%")
k4.metric("🏆 Avg Coach Score",    f"{avg_score:.1f}")
k5.metric("✉️ Email Drafts Ready", emails_ready)

st.markdown("<br>", unsafe_allow_html=True)

# ── Charts Row ───────────────────────────────────────────────────────
stage_counts = (
    calls_df.groupby("Pipeline_Stage", as_index=False)
    .size().rename(columns={"size": "Calls"})
)
score_counts = (
    calls_df.groupby("Coach_Score", as_index=False)
    .size().rename(columns={"size": "Calls"})
)

left, right = st.columns(2, gap="medium")
with left:
    with st.container(border=True):
        section_header("🔀", "Pipeline Stage Distribution")
        st.bar_chart(stage_counts.set_index("Pipeline_Stage"), height=260, color="#1976D2")
with right:
    with st.container(border=True):
        section_header("🎯", "Coaching Score Distribution")
        st.bar_chart(score_counts.set_index("Coach_Score"), height=260, color="#00BCD4")

st.markdown("<br>", unsafe_allow_html=True)

# ── Role-specific section ─────────────────────────────────────────────
if role == "Sales Manager":
    section_header("👔", "Manager Insights — Team Leaderboard")
    manager_df = (
        calls_df.groupby("Prospect_Name", as_index=False)
        .agg(
            Calls=("Call_ID", "count"),
            Upsells=("Upsell_Detected", "sum"),
            Avg_Coach_Score=("Coach_Score", "mean"),
            Last_Call=("Call_ID", "last"),
        )
        .sort_values(by=["Upsells", "Calls", "Avg_Coach_Score"], ascending=[False, False, False])
    )
    manager_df["Avg_Coach_Score"] = manager_df["Avg_Coach_Score"].round(1)
    st.dataframe(
        manager_df,
        column_config={
            "Upsells":        st.column_config.NumberColumn("💰 Upsells"),
            "Avg_Coach_Score": st.column_config.ProgressColumn("🏆 Avg Score", min_value=0, max_value=10),
            "Calls":          st.column_config.NumberColumn("📞 Calls"),
        },
        use_container_width=True, hide_index=True,
    )
else:
    section_header("⚡", "Rep Action Queue")
    action_queue = calls_df[
        (calls_df["Email_Draft"].str.strip() == "")
        | (calls_df["Coach_Score"] < 7)
        | (~calls_df["Upsell_Detected"])
    ][["Call_ID", "Prospect_Name", "Pipeline_Stage", "Upsell_Detected", "Coach_Score"]]
    if action_queue.empty:
        st.markdown(
            '<div style="background:#E8F5E9;border-left:4px solid #43A047;border-radius:0 10px 10px 0;'
            'padding:12px 18px;">✅ <strong>No pending actions.</strong> All calls are fully processed.</div>',
            unsafe_allow_html=True,
        )
    else:
        st.dataframe(
            action_queue,
            column_config={
                "Coach_Score":    st.column_config.ProgressColumn("🏆 Score", min_value=0, max_value=10),
                "Upsell_Detected": st.column_config.CheckboxColumn("💰 Upsell"),
            },
            use_container_width=True, hide_index=True,
        )

st.markdown("<br>", unsafe_allow_html=True)
section_header("📋", "Recent Calls")
st.dataframe(
    calls_df[["Call_ID", "Prospect_Name", "Pipeline_Stage", "Upsell_Detected", "Coach_Score"]].head(30),
    column_config={
        "Coach_Score":    st.column_config.ProgressColumn("🏆 Coach Score", min_value=0, max_value=10),
        "Upsell_Detected": st.column_config.CheckboxColumn("💰 Upsell"),
        "Pipeline_Stage": st.column_config.TextColumn("🔀 Stage"),
    },
    use_container_width=True, hide_index=True,
)
