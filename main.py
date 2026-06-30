import logging
import os
import smtplib
import time
import uuid
import asyncio
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any

import httpx
from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI
from pydantic import BaseModel, ConfigDict

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Vapi to Airtable Webhook")

MIN_AIRTABLE_INTERVAL_SECONDS = 0.21
_airtable_lock = asyncio.Lock()
_last_airtable_post_ts = 0.0


class VapiCallModel(BaseModel):
    id: str | None = None


class VapiAnalysisModel(BaseModel):
    structuredData: dict[str, Any] | None = None


class VapiMessageModel(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: str | None = None
    call: VapiCallModel | None = None
    transcript: str | None = None
    recordingUrl: str | None = None
    analysis: VapiAnalysisModel | None = None


class VapiWebhookPayload(BaseModel):
    model_config = ConfigDict(extra="allow")

    message: VapiMessageModel | None = None


def _coerce_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"true", "yes", "1", "y"}
    return False


def _coerce_int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(value)
    except (TypeError, ValueError):
        return default


def parse_end_of_call_report(payload: dict[str, Any]) -> dict[str, Any]:
    message = payload.get("message", {}) or {}
    call = message.get("call", {})
    analysis = message.get("analysis", {})
    structured_data = analysis.get("structuredData", {}) or {}

    call_id = call.get("id", "")
    if not call_id:
        call_id = f"fallback-{uuid.uuid4()}"

    return {
        "Call_ID": call_id,
        "Prospect_Name": structured_data.get("prospect_name", "Unknown"),
        "Transcript": message.get("transcript", ""),
        "Recording_URL": message.get("recordingUrl", ""),
        "Upsell_Detected": _coerce_bool(structured_data.get("upsell_detected", False)),
        "Email_Draft": structured_data.get("email_draft", ""),
        "Coach_Score": _coerce_int(structured_data.get("coach_score", 0), default=0),
    }


async def _respect_airtable_rate_limit() -> None:
    global _last_airtable_post_ts

    async with _airtable_lock:
        now = time.monotonic()
        wait_for = MIN_AIRTABLE_INTERVAL_SECONDS - (now - _last_airtable_post_ts)
        if wait_for > 0:
            await asyncio.sleep(wait_for)
        _last_airtable_post_ts = time.monotonic()


async def sync_to_airtable(parsed_data: dict[str, Any]) -> None:
    base_id = os.getenv("AIRTABLE_BASE_ID", "")
    table_name = os.getenv("AIRTABLE_TABLE_NAME", "")
    api_key = os.getenv("AIRTABLE_API_KEY", "")

    if not base_id or not table_name or not api_key:
        logger.error(
            "Missing Airtable environment variables. Required: AIRTABLE_BASE_ID, AIRTABLE_TABLE_NAME, AIRTABLE_API_KEY"
        )
        return

    url = f"https://api.airtable.com/v0/{base_id}/{table_name}"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    airtable_payload = {
        "fields": {
            "Call_ID": parsed_data.get("Call_ID", f"fallback-{uuid.uuid4()}"),
            "Prospect_Name": parsed_data.get("Prospect_Name", "Unknown"),
            "Transcript": parsed_data.get("Transcript", ""),
            "Recording_URL": parsed_data.get("Recording_URL", ""),
            "Upsell_Detected": parsed_data.get("Upsell_Detected", False),
            "Email_Draft": parsed_data.get("Email_Draft", ""),
            "Coach_Score": parsed_data.get("Coach_Score", 0),
        }
    }

    try:
        await _respect_airtable_rate_limit()
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(url, headers=headers, json=airtable_payload)
            response.raise_for_status()
            logger.info(
                "Airtable sync succeeded for call_id=%s",
                parsed_data.get("Call_ID", ""),
            )
    except httpx.RequestError as exc:
        logger.exception("Network error while syncing to Airtable: %s", exc)
    except httpx.HTTPStatusError as exc:
        logger.exception(
            "Airtable API returned status %s: %s",
            exc.response.status_code,
            exc.response.text,
        )
    except Exception:
        logger.exception("Unexpected error while syncing to Airtable")


def _format_transcript_html(raw: str) -> str:
    """Render each transcript line as a colour-coded conversation row."""
    if not raw or not raw.strip():
        return '<p style="color:#999;font-style:italic;">No transcript available.</p>'

    rows: list[str] = []
    for line in raw.strip().splitlines():
        line = line.strip()
        if not line:
            continue
        if line.lower().startswith("agent:"):
            speaker = line[:6]
            text    = line[6:].strip()
            rows.append(
                f'<tr>'
                f'<td style="padding:6px 0 6px 0;vertical-align:top;width:80px;">'
                f'<span style="display:inline-block;background:#1565C0;color:#fff;'
                f'border-radius:20px;padding:2px 10px;font-size:.72rem;font-weight:700;'
                f'white-space:nowrap;">🤖 Agent</span></td>'
                f'<td style="padding:6px 0 6px 10px;font-size:.88rem;color:#0B1F3A;line-height:1.6;">'
                f'{text}</td>'
                f'</tr>'
            )
        elif line.lower().startswith("prospect:"):
            text = line[9:].strip()
            rows.append(
                f'<tr>'
                f'<td style="padding:6px 0 6px 0;vertical-align:top;width:80px;">'
                f'<span style="display:inline-block;background:#546E7A;color:#fff;'
                f'border-radius:20px;padding:2px 10px;font-size:.72rem;font-weight:700;'
                f'white-space:nowrap;">👤 Prospect</span></td>'
                f'<td style="padding:6px 0 6px 10px;font-size:.88rem;color:#334155;line-height:1.6;">'
                f'{text}</td>'
                f'</tr>'
            )
        else:
            # Unknown speaker — show as-is
            rows.append(
                f'<tr><td colspan="2" style="padding:4px 0;font-size:.88rem;color:#555;">'
                f'{line}</td></tr>'
            )

    return (
        '<table width="100%" cellpadding="0" cellspacing="0" '
        'style="border-collapse:collapse;">'
        + "".join(rows)
        + "</table>"
    )


def _build_email_html(data: dict[str, Any]) -> str:
    prospect     = data.get("Prospect_Name", "Unknown")
    call_id      = data.get("Call_ID", "")
    transcript   = data.get("Transcript", "")
    upsell       = data.get("Upsell_Detected", False)
    email_draft  = data.get("Email_Draft", "").replace("\n", "<br>")
    coach_score  = int(data.get("Coach_Score", 0))

    upsell_badge = (
        '<span style="background:#E8F5E9;color:#2E7D32;border-radius:20px;padding:3px 12px;'
        'font-size:.85rem;font-weight:700;">✅ Upsell Opportunity Detected</span>'
        if upsell else
        '<span style="background:#F5F5F5;color:#777;border-radius:20px;padding:3px 12px;'
        'font-size:.85rem;">No Upsell Flagged</span>'
    )
    score_color  = "#43A047" if coach_score >= 8 else ("#FB8C00" if coach_score >= 5 else "#E53935")
    score_label  = "Strong 🏆" if coach_score >= 8 else ("Good ⚡" if coach_score >= 6 else ("Moderate 💡" if coach_score >= 4 else "Needs Work ❌"))
    score_pct    = min(coach_score * 10, 100)

    return f"""
<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"></head>
<body style="margin:0;padding:0;background:#F0F5FB;font-family:'Segoe UI',Arial,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background:#F0F5FB;padding:32px 0;">
    <tr><td align="center">
      <table width="620" cellpadding="0" cellspacing="0" style="background:#fff;border-radius:16px;
             overflow:hidden;box-shadow:0 4px 24px rgba(15,76,129,.12);">

        <!-- Header -->
        <tr><td style="background:linear-gradient(135deg,#0B1F3A,#1565C0);padding:28px 32px;">
          <div style="font-size:1.4rem;font-weight:800;color:#fff;">🤖 Intelligent Sales Rep</div>
          <div style="font-size:.9rem;color:#B3D9F7;margin-top:4px;">Call Completion Report</div>
        </td></tr>

        <!-- Prospect Card -->
        <tr><td style="padding:28px 32px 0;">
          <table width="100%" style="background:#F7FAFF;border-radius:12px;border-left:5px solid #1976D2;
                 padding:18px 20px;" cellpadding="0" cellspacing="0">
            <tr>
              <td>
                <div style="font-size:.72rem;color:#7A90A8;font-weight:700;text-transform:uppercase;
                     letter-spacing:.06em;">Prospect</div>
                <div style="font-size:1.4rem;font-weight:800;color:#0B1F3A;margin-top:2px;">{prospect}</div>
              </td>
              <td align="right">
                <div style="font-size:.72rem;color:#7A90A8;font-weight:700;text-transform:uppercase;
                     letter-spacing:.06em;">Call ID</div>
                <div style="font-size:.9rem;font-weight:600;color:#1565C0;margin-top:2px;
                     font-family:monospace;">{call_id}</div>
              </td>
            </tr>
          </table>
        </td></tr>

        <!-- Pipeline Steps -->
        <tr><td style="padding:20px 32px 0;">
          <div style="font-size:.72rem;color:#7A90A8;font-weight:700;text-transform:uppercase;
               letter-spacing:.06em;margin-bottom:12px;">Pipeline Status</div>
          <table width="100%" cellpadding="0" cellspacing="0">
            <tr>
              {''.join(
                f'<td align="center" style="padding:0 4px;">'
                f'<div style="background:{"#E3F2FD" if i < 4 else "#F5F5F5"};border-radius:10px;'
                f'padding:10px 6px;border:1px solid {"#1976D2" if i < 4 else "#E0E0E0"};">'
                f'<div style="font-size:1.1rem;">{icon}</div>'
                f'<div style="font-size:.65rem;font-weight:700;color:{"#1565C0" if i < 4 else "#aaa"};'
                f'margin-top:4px;">{label}</div></div></td>'
                for i, (icon, label) in enumerate([
                    ("📞","Transcribed"),("🗂️","CRM Synced"),
                    ("💰","Opportunity"),("✉️","Email Draft"),("🏆","Coached")
                ])
              )}
            </tr>
          </table>
        </td></tr>

        <!-- Upsell -->
        <tr><td style="padding:20px 32px 0;">
          <div style="font-size:.72rem;color:#7A90A8;font-weight:700;text-transform:uppercase;
               letter-spacing:.06em;margin-bottom:8px;">Upsell Signal</div>
          {upsell_badge}
        </td></tr>

        <!-- Coach Score -->
        <tr><td style="padding:20px 32px 0;">
          <div style="font-size:.72rem;color:#7A90A8;font-weight:700;text-transform:uppercase;
               letter-spacing:.06em;margin-bottom:8px;">Coach Score</div>
          <table width="100%" style="background:{score_color}12;border-radius:12px;padding:16px 20px;"
                 cellpadding="0" cellspacing="0">
            <tr>
              <td>
                <span style="font-size:2rem;font-weight:800;color:{score_color};">{coach_score}</span>
                <span style="font-size:1rem;color:#7A90A8;">&nbsp;/ 10 &mdash; {score_label}</span>
              </td>
            </tr>
            <tr><td style="padding-top:8px;">
              <div style="background:#E0E0E0;border-radius:20px;height:10px;width:100%;">
                <div style="background:{score_color};border-radius:20px;height:10px;
                     width:{score_pct}%;"></div>
              </div>
            </td></tr>
          </table>
        </td></tr>

        <!-- Transcript -->
        <tr><td style="padding:20px 32px 0;">
          <div style="font-size:.72rem;color:#7A90A8;font-weight:700;text-transform:uppercase;
               letter-spacing:.06em;margin-bottom:12px;">📋 Call Transcript</div>
          <div style="background:#F7FAFF;border-radius:10px;padding:18px 16px;
               border:1px solid #DDE8F7;">
            {_format_transcript_html(transcript)}
          </div>
        </td></tr>

        <!-- Email Draft -->
        <tr><td style="padding:20px 32px 0;">
          <div style="font-size:.72rem;color:#7A90A8;font-weight:700;text-transform:uppercase;
               letter-spacing:.06em;margin-bottom:8px;">Generated Follow-up Email Draft</div>
          <div style="background:#F0FDF4;border-radius:10px;padding:16px;font-size:.88rem;
               line-height:1.65;color:#1A3A2A;border:1px solid #C8E6C9;
               font-family:monospace;white-space:pre-wrap;">{email_draft if email_draft else "No email draft generated."}</div>
        </td></tr>

        <!-- Footer -->
        <tr><td style="padding:28px 32px;">
          <div style="border-top:1px solid #EEF2F8;padding-top:20px;font-size:.78rem;
               color:#7A90A8;text-align:center;">
            This report was auto-generated by the <strong>Intelligent Sales Rep Assistant</strong>.<br>
            Powered by Vapi &bull; FastAPI &bull; Airtable &bull; Streamlit
          </div>
        </td></tr>

      </table>
    </td></tr>
  </table>
</body>
</html>
"""


def _send_email_sync(data: dict[str, Any]) -> None:
    smtp_host  = os.getenv("SMTP_HOST", "")
    smtp_port  = int(os.getenv("SMTP_PORT", "587"))
    smtp_user  = os.getenv("SMTP_USER", "")
    smtp_pass  = os.getenv("SMTP_PASSWORD", "")
    notify_to  = os.getenv("NOTIFICATION_EMAIL", "")
    from_name  = os.getenv("SMTP_FROM_NAME", "Intelligent Sales Rep")

    if not all([smtp_host, smtp_user, smtp_pass, notify_to]):
        logger.warning(
            "Email notification skipped — SMTP_HOST, SMTP_USER, SMTP_PASSWORD, "
            "or NOTIFICATION_EMAIL not set in .env"
        )
        return

    prospect = data.get("Prospect_Name", "Unknown")
    call_id  = data.get("Call_ID", "")

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"📞 Call Completed: {prospect} — Sales Rep Report"
    msg["From"]    = f"{from_name} <{smtp_user}>"
    msg["To"]      = notify_to

    plain_text = (
        f"Call Completed: {prospect}\n"
        f"Call ID: {call_id}\n"
        f"Upsell Detected: {data.get('Upsell_Detected', False)}\n"
        f"Coach Score: {data.get('Coach_Score', 0)}/10\n\n"
        f"Transcript:\n{data.get('Transcript', '')}\n\n"
        f"Email Draft:\n{data.get('Email_Draft', '')}"
    )
    msg.attach(MIMEText(plain_text, "plain"))
    msg.attach(MIMEText(_build_email_html(data), "html"))

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as server:
            server.ehlo()
            server.starttls()
            server.login(smtp_user, smtp_pass)
            server.sendmail(smtp_user, notify_to, msg.as_string())
        logger.info("Confirmation email sent to %s for call_id=%s", notify_to, call_id)
    except smtplib.SMTPAuthenticationError:
        logger.error(
            "SMTP authentication failed. For Gmail: enable 2FA and use an App Password "
            "(myaccount.google.com/apppasswords). For Outlook: check SMTP AUTH is enabled."
        )
    except smtplib.SMTPException as exc:
        logger.exception("SMTP error while sending email: %s", exc)
    except OSError as exc:
        logger.exception("Network error while sending email: %s", exc)


async def send_confirmation_email(data: dict[str, Any]) -> None:
    await asyncio.to_thread(_send_email_sync, data)


async def process_end_of_call_report(payload_dict: dict[str, Any]) -> None:
    parsed_data = parse_end_of_call_report(payload_dict)
    await sync_to_airtable(parsed_data)
    await send_confirmation_email(parsed_data)


@app.post("/api/vapi/webhook")
async def vapi_webhook(payload: VapiWebhookPayload, background_tasks: BackgroundTasks) -> dict[str, str]:
    payload_dict = payload.model_dump()
    message = payload_dict.get("message", {}) or {}
    message_type = message.get("type", "")

    if message_type != "end-of-call-report":
        return {"status": "ignored", "reason": "Unsupported message type"}

    background_tasks.add_task(process_end_of_call_report, payload_dict)

    # Return immediately to avoid webhook sender timeouts.
    return {"status": "ok"}


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "healthy"}
