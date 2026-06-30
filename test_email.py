"""Detailed SMTP email diagnostics — run: python test_email.py"""
import os
import smtplib
import socket
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from dotenv import load_dotenv

load_dotenv()

SMTP_HOST  = os.getenv("SMTP_HOST", "").strip()
SMTP_PORT  = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER  = os.getenv("SMTP_USER", "").strip()
SMTP_PASS  = os.getenv("SMTP_PASSWORD", "").strip()
NOTIFY_TO  = os.getenv("NOTIFICATION_EMAIL", "").strip()

print("=" * 60)
print("  SMTP Email Diagnostics")
print("=" * 60)
print(f"  HOST     : {SMTP_HOST}:{SMTP_PORT}")
print(f"  FROM     : {SMTP_USER}")
print(f"  TO       : {NOTIFY_TO}")
print(f"  PASSWORD : {'*' * len(SMTP_PASS)} ({len(SMTP_PASS)} chars)")
print()

# ── Step 1: DNS / Network reachability ──────────────────────────────
print("[Step 1] Testing network connection to SMTP server...")
try:
    ip = socket.gethostbyname(SMTP_HOST)
    s  = socket.create_connection((SMTP_HOST, SMTP_PORT), timeout=8)
    s.close()
    print(f"  [PASS] Reached {SMTP_HOST}:{SMTP_PORT} ({ip})")
except Exception as e:
    print(f"  [FAIL] Cannot reach {SMTP_HOST}:{SMTP_PORT} — {e}")
    print("         Check firewall / internet connection.")
    raise SystemExit(1)

# ── Step 2: SMTP handshake + auth ───────────────────────────────────
print("[Step 2] Connecting and authenticating...")
try:
    server = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20)
    server.set_debuglevel(0)
    server.ehlo()
    server.starttls()
    server.ehlo()
    server.login(SMTP_USER, SMTP_PASS)
    print("  [PASS] Authenticated successfully!")
except smtplib.SMTPAuthenticationError as e:
    print(f"  [FAIL] Authentication rejected by Gmail (535).")
    print(f"         Server said: {e.smtp_error.decode() if isinstance(e.smtp_error, bytes) else e.smtp_error}")
    print()
    print("  HOW TO FIX:")
    print("  1. Go to https://myaccount.google.com/security")
    print("  2. Make sure '2-Step Verification' is ON for tirrisrinu6@gmail.com")
    print("  3. Go to https://myaccount.google.com/apppasswords")
    print("  4. Create a NEW App Password (App=Mail, Device=Windows PC)")
    print("  5. Copy the 16-char password (WITH or WITHOUT spaces) into .env SMTP_PASSWORD")
    print("  6. Run this script again")
    raise SystemExit(1)
except smtplib.SMTPException as e:
    print(f"  [FAIL] SMTP error: {e}")
    raise SystemExit(1)

# ── Step 3: Send test email ──────────────────────────────────────────
print("[Step 3] Sending test email...")
msg = MIMEMultipart("alternative")
msg["Subject"] = "✅ Test — Intelligent Sales Rep Email Working"
msg["From"]    = f"Intelligent Sales Rep <{SMTP_USER}>"
msg["To"]      = NOTIFY_TO

html = f"""
<html><body style="font-family:Segoe UI,Arial;background:#F0F5FB;padding:30px;">
  <div style="max-width:600px;margin:auto;background:#fff;border-radius:14px;
              padding:30px;box-shadow:0 4px 20px rgba(15,76,129,.12);">
    <h2 style="color:#0B1F3A;border-left:5px solid #1976D2;padding-left:14px;">&#x1F916; Intelligent Sales Rep</h2>
    <p style="color:#334155;">This is a <strong>test email</strong> confirming that the SMTP email notification is
    correctly configured and working.</p>
    <div style="background:#E8F5E9;border-radius:10px;padding:16px;margin-top:16px;">
      <strong style="color:#2E7D32;">&#x2705; SMTP Connection Verified</strong><br>
      <small style="color:#555;">FROM: {SMTP_USER} &rarr; TO: {NOTIFY_TO}</small>
    </div>
    <p style="color:#7A90A8;font-size:.8rem;margin-top:20px;">You will receive this same style of report
    automatically after every completed Vapi call.</p>
  </div>
</body></html>
"""
msg.attach(MIMEText(f"SMTP test successful. FROM: {SMTP_USER} TO: {NOTIFY_TO}", "plain"))
msg.attach(MIMEText(html, "html"))

try:
    server.sendmail(SMTP_USER, NOTIFY_TO, msg.as_string())
    server.quit()
    print(f"  [PASS] Email sent successfully to {NOTIFY_TO}")
    print()
    print("=" * 60)
    print("  SUCCESS — Check your inbox at", NOTIFY_TO)
    print("  Also check Spam/Junk folder if not in inbox.")
    print("=" * 60)
except smtplib.SMTPException as e:
    print(f"  [FAIL] Send failed: {e}")
    raise SystemExit(1)

