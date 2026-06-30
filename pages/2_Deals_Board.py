import streamlit as st

from sales_dashboard.common import (
    build_deals_board,
    init_page,
    load_filtered_calls,
    render_role_hint,
    section_header,
    stage_pill,
)

init_page(
    page_title="Deals Board",
    caption="Kanban-style pipeline — Discovery → Qualified → Proposal → Closed Won.",
)

calls_df, role = load_filtered_calls()
render_role_hint(role)

if calls_df.empty:
    st.warning("No calls available for deals analysis.")
    st.stop()

deals_df = build_deals_board(calls_df)

if role == "Sales Rep":
    deals_df = deals_df[deals_df["Stage"].isin(["Proposal", "Closed Won", "Qualified"])]

if deals_df.empty:
    st.info("No deals after current role/filter settings.")
    st.stop()

# ── Summary KPIs ─────────────────────────────────────────────────────────
section_header("📊", "Pipeline Summary")
stages_all  = ["Discovery", "Qualified", "Proposal", "Closed Won"]
stage_counts = deals_df["Stage"].value_counts()

k_cols = st.columns(4)
stage_icons  = {"Discovery": "🔍", "Qualified": "✅", "Proposal": "📎", "Closed Won": "🏆"}
stage_colors = {"Discovery": "#7C4DFF", "Qualified": "#1976D2", "Proposal": "#E65100", "Closed Won": "#2E7D32"}
for col, stage in zip(k_cols, stages_all):
    col.metric(f"{stage_icons.get(stage,'')} {stage}", stage_counts.get(stage, 0))

st.markdown("<br>", unsafe_allow_html=True)

# ── Stage Distribution Chart ─────────────────────────────────────────────────
with st.container(border=True):
    section_header("📈", "Stage Distribution")
    stage_chart_df = deals_df.groupby("Stage", as_index=False).size().rename(columns={"size": "Deals"})
    st.bar_chart(stage_chart_df.set_index("Stage"), height=200, color="#1976D2")

st.markdown("<br>", unsafe_allow_html=True)

# ── Kanban Board ─────────────────────────────────────────────────────────
section_header("🗂️", "Kanban Board")

col_bg = {"Discovery": "#EDE7F6", "Qualified": "#E3F2FD", "Proposal": "#FFF3E0", "Closed Won": "#E8F5E9"}
col_hd = {"Discovery": "#512DA8", "Qualified": "#1565C0", "Proposal": "#E65100", "Closed Won": "#2E7D32"}
col_bd = {"Discovery": "#7C4DFF", "Qualified": "#1976D2", "Proposal": "#FB8C00", "Closed Won": "#43A047"}

kanban_cols = st.columns(len(stages_all), gap="small")
for col, stage in zip(kanban_cols, stages_all):
    with col:
        bg  = col_bg.get(stage, "#F5F5F5")
        hd  = col_hd.get(stage, "#333")
        bd  = col_bd.get(stage, "#999")
        icon = stage_icons.get(stage, "")
        count = stage_counts.get(stage, 0)
        st.markdown(
            f'<div style="background:{bg};border-radius:14px;padding:14px 12px;'
            f'border:1px solid {bd}30;min-height:140px;">'
            f'<div style="font-size:.75rem;font-weight:800;text-transform:uppercase;'
            f'letter-spacing:.08em;color:{hd};padding:6px 10px;border-radius:8px;'
            f'background:rgba(255,255,255,.55);text-align:center;margin-bottom:10px;">'
            f'{icon} {stage} &nbsp;<span style="background:{hd};color:#fff;border-radius:10px;'
            f'padding:1px 8px;font-size:.7rem;">{count}</span></div>',
            unsafe_allow_html=True,
        )
        stage_deals = deals_df[deals_df["Stage"] == stage]
        if stage_deals.empty:
            st.markdown('<p style="color:#aaa;font-size:.82rem;text-align:center;margin-top:12px;">No deals</p>', unsafe_allow_html=True)
        else:
            for _, deal in stage_deals.iterrows():
                upsell_tag = (
                    '<span style="background:#E8F5E9;color:#2E7D32;border-radius:10px;'
                    'padding:1px 8px;font-size:.7rem;font-weight:700;">&#128176; Upsell</span>'
                    if deal["Upsell_Flagged"] else ""
                )
                st.markdown(
                    f'<div style="background:#fff;border-radius:10px;padding:12px 14px;'
                    f'margin-bottom:10px;box-shadow:0 2px 8px rgba(15,76,129,.09);'
                    f'border-left:4px solid {bd};">'
                    f'<div style="font-weight:700;font-size:.9rem;color:#0B1F3A;">{deal["Deal"]}</div>'
                    f'<div style="font-size:.78rem;color:#7A90A8;margin-top:4px;">'
                    f'&#128222; {int(deal["Calls"])} calls &nbsp;|&nbsp; &#127942; {float(deal["Avg_Coach_Score"]):.1f}/10</div>'
                    f'<div style="margin-top:6px;">{upsell_tag}</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
        st.markdown('</div>', unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ── Deals Table ──────────────────────────────────────────────────────────
section_header("📋", "All Deals")
st.dataframe(
    deals_df[["Deal", "Stage", "Calls", "Upsell_Flagged", "Avg_Coach_Score", "Last_Call_ID"]],
    column_config={
        "Stage":           st.column_config.TextColumn("🔀 Stage"),
        "Calls":           st.column_config.NumberColumn("📞 Calls"),
        "Upsell_Flagged":  st.column_config.CheckboxColumn("💰 Upsell"),
        "Avg_Coach_Score": st.column_config.ProgressColumn("🏆 Avg Score", min_value=0, max_value=10),
    },
    use_container_width=True, hide_index=True,
)
