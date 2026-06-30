import json
import os
import uuid
from typing import Any

from dotenv import load_dotenv
import httpx

load_dotenv()
import pandas as pd
import streamlit as st
from streamlit_airtable import AirtableConnection
from streamlit_autorefresh import st_autorefresh  # type: ignore[reportMissingImports]


_CSS = """
<style>
/* ── Global ──────────────────────────────────────────────────────── */
.stApp { background: #F0F5FB; font-family: 'Inter','Segoe UI',sans-serif; }

/* ── Hide default Streamlit sidebar nav ──────────────────────────── */
[data-testid="stSidebarNav"] { display: none !important; }

/* ── Sidebar ─────────────────────────────────────────────────────── */
[data-testid="stSidebar"] {
    background: linear-gradient(160deg, #0B1F3A 0%, #1565C0 100%) !important;
}
[data-testid="stSidebar"] * { color: #E8F4FD !important; }
[data-testid="stSidebar"] .stButton > button {
    background: rgba(255,255,255,0.15) !important;
    border: 1px solid rgba(255,255,255,0.30) !important;
    color: #fff !important; border-radius: 8px;
}
[data-testid="stSidebar"] .stButton > button:hover {
    background: rgba(255,255,255,0.28) !important;
}
[data-testid="stSidebarNav"] a { color: #B3D9F7 !important; border-radius: 8px; }
[data-testid="stSidebarNav"] a:hover {
    color: #fff !important; background: rgba(255,255,255,0.12) !important;
}
[data-testid="stSidebarNav"] a[aria-current="page"] {
    background: rgba(255,255,255,0.18) !important; color: #fff !important;
    font-weight: 700 !important;
}

/* ── Metric cards ───────────────────────────────────────────────── */
[data-testid="metric-container"] {
    background: #fff;
    border-radius: 14px;
    padding: 18px 22px !important;
    box-shadow: 0 2px 14px rgba(15,76,129,0.10);
    border-left: 5px solid #1976D2;
    transition: transform .18s ease, box-shadow .18s ease;
}
[data-testid="metric-container"]:hover {
    transform: translateY(-3px);
    box-shadow: 0 8px 24px rgba(15,76,129,0.16);
}
[data-testid="stMetricLabel"] {
    color: #5A6A80 !important; font-size: 0.76rem !important;
    font-weight: 700 !important; text-transform: uppercase; letter-spacing: .05em;
}
[data-testid="stMetricValue"] {
    color: #0B1F3A !important; font-size: 2rem !important; font-weight: 800 !important;
}

/* ── Bordered containers / cards ─────────────────────────────────── */
[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 16px !important;
    border: 1px solid #DDE8F7 !important;
    box-shadow: 0 2px 12px rgba(15,76,129,0.07) !important;
    background: #fff !important;
}

/* ── Buttons ────────────────────────────────────────────────────── */
.stButton > button {
    border-radius: 9px; font-weight: 600;
    transition: all .18s ease;
}
.stFormSubmitButton > button, .stButton > button[kind="primary"] {
    background: linear-gradient(135deg,#1565C0,#1976D2) !important;
    border: none !important; color: #fff !important;
}
.stFormSubmitButton > button:hover, .stButton > button[kind="primary"]:hover {
    background: linear-gradient(135deg,#0D47A1,#1565C0) !important;
    box-shadow: 0 5px 16px rgba(21,101,192,.40) !important;
}

/* ── Headings ──────────────────────────────────────────────────── */
h1 { color: #0B1F3A !important; font-weight: 800 !important; }
h2 { color: #1565C0 !important; font-weight: 700 !important; }
h3 { color: #1A3A5C !important; font-weight: 600 !important; }

/* ── Expanders ─────────────────────────────────────────────────── */
[data-testid="stExpander"] {
    border-radius: 12px !important; border: 1px solid #DDE8F7 !important;
    background: #fff !important; margin-bottom: 10px !important;
}
[data-testid="stExpander"] summary { font-weight: 600 !important; color: #0B1F3A !important; }

/* ── Data tables ───────────────────────────────────────────────── */
[data-testid="stDataFrame"] { border-radius: 12px; overflow: hidden;
    box-shadow: 0 2px 10px rgba(0,0,0,.06); }

/* ── Inputs ────────────────────────────────────────────────────── */
[data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea,
[data-testid="stSelectbox"] > div > div {
    border-radius: 9px !important; border-color: #C5D9F0 !important;
}

/* ── Alerts ────────────────────────────────────────────────────── */
[data-testid="stAlert"] { border-radius: 10px !important; }

/* ── Dividers ──────────────────────────────────────────────────── */
hr { border-color: #DDE8F7 !important; margin: 1.2rem 0 !important; }

/* ── Caption ───────────────────────────────────────────────────── */
.stCaption, small { color: #7A90A8 !important; }

/* ── Page section header helper ────────────────────────────────── */
.section-header {
    display: flex; align-items: center; gap: 10px;
    background: linear-gradient(90deg,#EBF3FD,transparent);
    border-left: 4px solid #1976D2; border-radius: 0 8px 8px 0;
    padding: 10px 16px; margin: 18px 0 10px;
}
.section-header span { font-size: 1.15rem; font-weight: 700; color: #0B1F3A; }

/* ── Priority badge ─────────────────────────────────────────────── */
.badge-high   { background:#FDECEA; color:#C62828; border-radius:20px; padding:3px 12px; font-size:.78rem; font-weight:700; }
.badge-medium { background:#FFF8E1; color:#E65100; border-radius:20px; padding:3px 12px; font-size:.78rem; font-weight:700; }
.badge-low    { background:#E8F5E9; color:#2E7D32; border-radius:20px; padding:3px 12px; font-size:.78rem; font-weight:700; }

/* ── Stage pill ─────────────────────────────────────────────────── */
.stage-pill { border-radius:20px; padding:3px 12px; font-size:.78rem; font-weight:700; display:inline-block; }
.stage-discovery  { background:#EDE7F6; color:#512DA8; }
.stage-qualified  { background:#E3F2FD; color:#1565C0; }
.stage-proposal   { background:#FFF3E0; color:#E65100; }
.stage-closed-won { background:#E8F5E9; color:#2E7D32; }

/* ── Kanban card ────────────────────────────────────────────────── */
.kanban-col {
    background: #F7FAFF; border-radius: 14px; padding: 14px 12px;
    border: 1px solid #DDE8F7; min-height: 120px;
}
.kanban-col-header {
    font-size: .78rem; font-weight: 800; text-transform: uppercase;
    letter-spacing: .08em; padding: 6px 10px; border-radius: 8px;
    margin-bottom: 10px; text-align: center;
}
.kanban-card {
    background: #fff; border-radius: 10px; padding: 12px 14px;
    margin-bottom: 10px; box-shadow: 0 2px 8px rgba(15,76,129,.08);
    border-left: 4px solid #1976D2; font-size: .88rem;
}
.kanban-card:hover { box-shadow: 0 5px 16px rgba(15,76,129,.15); transform: translateY(-1px); }

/* ── Pipeline step header ──────────────────────────────────────── */
.step-header-done { border-left: 5px solid #43A047 !important; }
.step-header-pending { border-left: 5px solid #90A4AE !important; }

/* ── Score bar ──────────────────────────────────────────────────── */
.score-bar-wrap { background:#E3ECF8; border-radius:20px; height:12px; width:100%; margin-top:6px; overflow:hidden; }
.score-bar-fill { height:12px; border-radius:20px; background:linear-gradient(90deg,#1976D2,#00BCD4); }
</style>
"""


def inject_custom_css() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def section_header(icon: str, title: str) -> None:
    st.markdown(
        f'<div class="section-header"><span>{icon}&nbsp;&nbsp;{title}</span></div>',
        unsafe_allow_html=True,
    )


def priority_badge(priority: str) -> str:
    cls = {"High": "badge-high", "Medium": "badge-medium", "Low": "badge-low"}.get(priority, "badge-low")
    return f'<span class="{cls}">{priority}</span>'


def stage_pill(stage: str) -> str:
    cls = {
        "Discovery": "stage-discovery",
        "Qualified": "stage-qualified",
        "Proposal": "stage-proposal",
        "Closed Won": "stage-closed-won",
    }.get(stage, "stage-qualified")
    return f'<span class="stage-pill {cls}">{stage}</span>'


def score_bar(score: int, max_score: int = 10) -> str:
    pct = min(int(score / max_score * 100), 100)
    color = "#43A047" if score >= 8 else ("#FB8C00" if score >= 5 else "#E53935")
    return (
        f'<div class="score-bar-wrap">'
        f'<div class="score-bar-fill" style="width:{pct}%;background:{color};"></div>'
        f'</div>'
    )


def init_page(page_title: str, caption: str) -> None:
    st.set_page_config(
        page_title=page_title,
        layout="wide",
        initial_sidebar_state="expanded",
        page_icon="🤖",
    )
    inject_custom_css()
    st.markdown(
        '<h1 style="margin-bottom:0">🤖 Intelligent Sales Rep Assistant</h1>',
        unsafe_allow_html=True,
    )
    st.markdown(f'<p style="color:#7A90A8;margin-top:4px;font-size:.92rem">{caption}</p>', unsafe_allow_html=True)
    st.markdown("<hr style='margin-top:8px'>", unsafe_allow_html=True)


def render_page_links() -> None:
    st.sidebar.markdown(
        """
<div style="display:flex;flex-direction:column;gap:4px;margin-bottom:8px;">
  <a href="http://localhost:8501/" target="_self"
     style="display:block;padding:9px 14px;border-radius:8px;color:#E8F4FD;
            text-decoration:none;font-size:.9rem;font-weight:500;
            transition:background .15s;">🏠&nbsp;&nbsp;Dashboard</a>
  <a href="http://localhost:8501/Contacts_360" target="_self"
     style="display:block;padding:9px 14px;border-radius:8px;color:#E8F4FD;
            text-decoration:none;font-size:.9rem;font-weight:500;">👥&nbsp;&nbsp;Contacts 360</a>
  <a href="http://localhost:8501/Deals_Board" target="_self"
     style="display:block;padding:9px 14px;border-radius:8px;color:#E8F4FD;
            text-decoration:none;font-size:.9rem;font-weight:500;">💼&nbsp;&nbsp;Deals Board</a>
  <a href="http://localhost:8501/Call_Intelligence" target="_self"
     style="display:block;padding:9px 14px;border-radius:8px;color:#E8F4FD;
            text-decoration:none;font-size:.9rem;font-weight:500;">🧠&nbsp;&nbsp;Call Intelligence</a>
  <a href="http://localhost:8501/Demo_Control_Center" target="_self"
     style="display:block;padding:9px 14px;border-radius:8px;color:#E8F4FD;
            text-decoration:none;font-size:.9rem;font-weight:500;">🎛️&nbsp;&nbsp;Demo Control Center</a>
</div>
        """,
        unsafe_allow_html=True,
    )
    st.sidebar.divider()


def to_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"true", "yes", "1", "y"}
    return False


def to_int(value: object, default: int = 0) -> int:
    try:
        if value in (None, ""):
            return default
        return int(value)
    except (TypeError, ValueError):
        return default


def compute_call_stage(row: pd.Series) -> str:
    has_transcript = bool(str(row.get("Transcript", "")).strip())
    has_crm = bool(str(row.get("Call_ID", "")).strip()) and bool(str(row.get("Prospect_Name", "")).strip())
    has_opportunity = to_bool(row.get("Upsell_Detected", False))
    has_email = bool(str(row.get("Email_Draft", "")).strip())
    has_coaching = to_int(row.get("Coach_Score", 0), 0) > 0

    if has_coaching:
        return "Coaching Complete"
    if has_email:
        return "Email Drafted"
    if has_opportunity:
        return "Opportunity Flagged"
    if has_crm:
        return "CRM Updated"
    if has_transcript:
        return "Transcribed"
    return "Received"


@st.cache_data(ttl=10)
def load_records(base_id: str, table_id: str) -> pd.DataFrame:
    conn = st.connection("airtable", type=AirtableConnection)
    data = conn.query(base_id=base_id, table_id=table_id, ttl=10)
    if data is None:
        return pd.DataFrame()
    if not isinstance(data, pd.DataFrame):
        data = pd.DataFrame(data)
    return data.copy()


def normalize_calls(df: pd.DataFrame) -> pd.DataFrame:
    required_columns = [
        "Call_ID",
        "Prospect_Name",
        "Transcript",
        "Recording_URL",
        "Upsell_Detected",
        "Email_Draft",
        "Coach_Score",
    ]
    for col in required_columns:
        if col not in df.columns:
            df[col] = ""

    df["Call_ID"] = df["Call_ID"].fillna("").astype(str)
    df["Prospect_Name"] = df["Prospect_Name"].fillna("Unknown").astype(str)
    df["Transcript"] = df["Transcript"].fillna("").astype(str)
    df["Recording_URL"] = df["Recording_URL"].fillna("").astype(str)
    df["Email_Draft"] = df["Email_Draft"].fillna("").astype(str)
    df["Upsell_Detected"] = df["Upsell_Detected"].apply(to_bool)
    df["Coach_Score"] = df["Coach_Score"].apply(lambda x: to_int(x, 0))
    df["Pipeline_Stage"] = df.apply(compute_call_stage, axis=1)
    return df


def build_contacts_360(df: pd.DataFrame) -> pd.DataFrame:
    contacts = (
        df.sort_values(by=["Prospect_Name", "Coach_Score"], ascending=[True, False])
        .groupby("Prospect_Name", as_index=False)
        .agg(
            Calls=("Call_ID", "count"),
            Upsells=("Upsell_Detected", "sum"),
            Avg_Coach_Score=("Coach_Score", "mean"),
            Best_Coach_Score=("Coach_Score", "max"),
            Latest_Transcript=("Transcript", "last"),
            Latest_Email_Draft=("Email_Draft", "last"),
            Latest_Recording_URL=("Recording_URL", "last"),
            Last_Call_ID=("Call_ID", "last"),
        )
    )
    contacts["Avg_Coach_Score"] = contacts["Avg_Coach_Score"].round(1)
    contacts["Priority"] = contacts.apply(
        lambda r: "High" if r["Upsells"] > 0 else ("Medium" if r["Avg_Coach_Score"] >= 6 else "Low"),
        axis=1,
    )
    return contacts.sort_values(
        by=["Priority", "Upsells", "Calls", "Avg_Coach_Score"],
        ascending=[True, False, False, False],
    )


def build_deals_board(df: pd.DataFrame) -> pd.DataFrame:
    deals = (
        df.groupby("Prospect_Name", as_index=False)
        .agg(
            Calls=("Call_ID", "count"),
            Upsell_Flagged=("Upsell_Detected", "max"),
            Avg_Coach_Score=("Coach_Score", "mean"),
            Last_Call_ID=("Call_ID", "last"),
            Last_Email_Draft=("Email_Draft", "last"),
        )
        .rename(columns={"Prospect_Name": "Deal"})
    )
    deals["Avg_Coach_Score"] = deals["Avg_Coach_Score"].fillna(0).round(1)

    def classify_stage(row: pd.Series) -> str:
        if row["Upsell_Flagged"] and row["Avg_Coach_Score"] >= 8:
            return "Closed Won"
        if row["Upsell_Flagged"]:
            return "Proposal"
        if row["Calls"] >= 2:
            return "Qualified"
        return "Discovery"

    deals["Stage"] = deals.apply(classify_stage, axis=1)
    return deals


def apply_filters(df: pd.DataFrame, search_term: str, only_upsells: bool, min_coach: int) -> pd.DataFrame:
    out = df.copy()
    if search_term:
        out = out[out["Prospect_Name"].str.lower().str.contains(search_term, na=False)]
    if only_upsells:
        out = out[out["Upsell_Detected"]]
    if min_coach > 0:
        out = out[out["Coach_Score"] >= min_coach]
    return out


def ensure_filters() -> tuple[str, bool, int, str, bool]:
    with st.sidebar:
        render_page_links()
        st.header("Global Controls")
        role = st.radio("Role View", ["Sales Rep", "Sales Manager"], index=0)
        auto_refresh = st.toggle("Auto refresh every 15s", value=True)
        if st.button("Manual Refresh", width="stretch"):
            st.cache_data.clear()
            st.rerun()

        st.divider()
        search_term = st.text_input("Filter by prospect", value="").strip().lower()
        only_upsells = st.checkbox("Show only upsell opportunities", value=False)
        min_coach = st.slider("Minimum coach score", min_value=0, max_value=10, value=0)

    if auto_refresh:
        st_autorefresh(interval=15000, key="calls_autorefresh")

    return search_term, only_upsells, min_coach, role, auto_refresh


def load_filtered_calls() -> tuple[pd.DataFrame, str]:
    base_id = st.secrets.get("airtable", {}).get("base_id", "")
    table_id = st.secrets.get("airtable", {}).get("table_id", "")
    if not base_id or not table_id:
        st.error("Missing Airtable secrets. Add [airtable].base_id and [airtable].table_id in .streamlit/secrets.toml")
        st.stop()

    search_term, only_upsells, min_coach, role, _ = ensure_filters()

    raw_df = load_records(base_id=base_id, table_id=table_id)
    if raw_df.empty:
        return pd.DataFrame(columns=["Call_ID", "Prospect_Name", "Transcript", "Recording_URL", "Upsell_Detected", "Email_Draft", "Coach_Score", "Pipeline_Stage"]), role

    calls_df = normalize_calls(raw_df)
    return apply_filters(calls_df, search_term, only_upsells, min_coach), role


def render_role_hint(role: str) -> None:
    if role == "Sales Manager":
        st.markdown(
            '<div style="background:linear-gradient(90deg,#E8F0FE,#EDE7F6);border-left:4px solid #7C4DFF;'
            'border-radius:0 10px 10px 0;padding:10px 16px;margin-bottom:12px;font-size:.9rem;">'
            '👔 <strong>Manager View</strong> — Team-level metrics, pipeline health, and portfolio oversight.</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<div style="background:linear-gradient(90deg,#E3F2FD,#E8F5E9);border-left:4px solid #1976D2;'
            'border-radius:0 10px 10px 0;padding:10px 16px;margin-bottom:12px;font-size:.9rem;">'
            '🎯 <strong>Sales Rep View</strong> — Call-level actions, follow-ups, and coaching improvements.</div>',
            unsafe_allow_html=True,
        )


def send_test_call_event(webhook_url: str, prospect_name: str, transcript: str, upsell: bool, coach_score: int) -> tuple[bool, str]:
    payload = {
        "message": {
            "type": "end-of-call-report",
            "call": {"id": f"ui-test-{uuid.uuid4().hex[:8]}"},
            "transcript": transcript,
            "recordingUrl": "",
            "analysis": {
                "structuredData": {
                    "prospect_name": prospect_name,
                    "upsell_detected": upsell,
                    "email_draft": f"Hi {prospect_name}, thank you for your time today. Here is a quick follow-up.",
                    "coach_score": coach_score,
                }
            },
        }
    }
    try:
        response = httpx.post(webhook_url, json=payload, timeout=20.0)
        response.raise_for_status()
        return True, "Test call submitted successfully. Dashboard refreshing..."
    except Exception as exc:
        return False, f"Failed to send test event: {exc}"


def trigger_vapi_outbound_call(
    api_key: str,
    assistant_id: str,
    customer_number: str,
    phone_number_id: str,
    metadata: dict[str, Any] | None = None,
) -> tuple[bool, str]:
    payload: dict[str, Any] = {
        "assistantId": assistant_id,
        "customer": {"number": customer_number},
    }
    if phone_number_id.strip():
        payload["phoneNumberId"] = phone_number_id.strip()
    if metadata:
        payload["metadata"] = metadata

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    try:
        response = httpx.post("https://api.vapi.ai/call", headers=headers, json=payload, timeout=25.0)
        response.raise_for_status()
        body = response.json()
        call_id = body.get("id", "unknown")
        return True, f"Outbound call triggered successfully. Vapi call id: {call_id}"
    except httpx.HTTPStatusError as exc:
        return False, f"Vapi API error {exc.response.status_code}: {exc.response.text}"
    except Exception as exc:
        return False, f"Failed to trigger Vapi outbound call: {exc}"


def trigger_vapi_raw_payload(api_key: str, raw_payload: str) -> tuple[bool, str]:
    try:
        payload = json.loads(raw_payload)
    except json.JSONDecodeError as exc:
        return False, f"Invalid JSON payload: {exc}"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    try:
        response = httpx.post("https://api.vapi.ai/call", headers=headers, json=payload, timeout=25.0)
        response.raise_for_status()
        body = response.json()
        return True, f"Raw payload sent. Vapi call id: {body.get('id', 'unknown')}"
    except httpx.HTTPStatusError as exc:
        return False, f"Vapi API error {exc.response.status_code}: {exc.response.text}"
    except Exception as exc:
        return False, f"Failed to submit raw payload: {exc}"


def get_default_vapi_api_key() -> str:
    return os.getenv("VAPI_API_KEY", "")


def get_default_webhook_url() -> str:
    base = os.getenv("BACKEND_URL", "http://localhost:8002").rstrip("/")
    return f"{base}/api/vapi/webhook"


def get_default_vapi_assistant_id() -> str:
    return os.getenv("VAPI_ASSISTANT_ID", "")


def get_default_vapi_phone_number_id() -> str:
    return os.getenv("VAPI_PHONE_NUMBER_ID", "")
