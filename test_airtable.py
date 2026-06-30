"""
Airtable Setup Validator
Run: python test_airtable.py
Checks token, base ID, table fields, inserts a test record, then deletes it.
"""
import os
import sys
import uuid

import httpx
from dotenv import load_dotenv

load_dotenv()

AIRTABLE_API_KEY  = os.getenv("AIRTABLE_API_KEY", "")
AIRTABLE_BASE_ID  = os.getenv("AIRTABLE_BASE_ID", "").split("/")[0]  # strip any accidental /tableId suffix
AIRTABLE_TABLE    = os.getenv("AIRTABLE_TABLE_NAME", "SalesAgentCalls")

BASE_URL = f"https://api.airtable.com/v0/{AIRTABLE_BASE_ID}/{AIRTABLE_TABLE}"
HEADERS  = {
    "Authorization": f"Bearer {AIRTABLE_API_KEY}",
    "Content-Type":  "application/json",
}

REQUIRED_FIELDS = [
    "Call_ID",
    "Prospect_Name",
    "Transcript",
    "Recording_URL",
    "Upsell_Detected",
    "Email_Draft",
    "Coach_Score",
]

# ── helpers ──────────────────────────────────────────────────────────────────

def ok(msg: str) -> None:
    print(f"  [PASS] {msg}")

def fail(msg: str) -> None:
    print(f"  [FAIL] {msg}")
    sys.exit(1)

def warn(msg: str) -> None:
    print(f"  [WARN] {msg}")

# ── steps ────────────────────────────────────────────────────────────────────

def step_check_env() -> None:
    print("\n[Step 1] Checking .env variables...")
    if not AIRTABLE_API_KEY or "xxxxxxxxx" in AIRTABLE_API_KEY:
        fail("AIRTABLE_API_KEY is not set. Edit .env and paste your real token (starts with pat_).")
    if not AIRTABLE_BASE_ID or "xxxxxxxxx" in AIRTABLE_BASE_ID:
        fail("AIRTABLE_BASE_ID is not set. Edit .env and paste your real base ID (starts with app).")
    if not AIRTABLE_TABLE:
        fail("AIRTABLE_TABLE_NAME is empty. Set it to 'SalesCalls' in .env.")
    ok(f"API key   : {AIRTABLE_API_KEY[:12]}...")
    ok(f"Base ID   : {AIRTABLE_BASE_ID}")
    ok(f"Table name: {AIRTABLE_TABLE}")


def step_check_token() -> None:
    print("\n[Step 2] Validating Airtable personal access token...")
    try:
        r = httpx.get(
            "https://api.airtable.com/v0/meta/whoami",
            headers={"Authorization": f"Bearer {AIRTABLE_API_KEY}"},
            timeout=10,
        )
        if r.status_code == 200:
            ok(f"Token is valid. User ID: {r.json().get('id', 'unknown')}")
        elif r.status_code == 401:
            fail("Token rejected (401 Unauthorized). Re-generate the token in Airtable → Developer Hub.")
        else:
            fail(f"Unexpected status {r.status_code}: {r.text}")
    except httpx.RequestError as exc:
        fail(f"Network error: {exc}")


def step_check_table_fields() -> None:
    print("\n[Step 3] Checking table fields via schema API...")
    schema_url = f"https://api.airtable.com/v0/meta/bases/{AIRTABLE_BASE_ID}/tables"
    try:
        r = httpx.get(schema_url, headers=HEADERS, timeout=10)
        if r.status_code == 403:
            warn("schema.bases:read scope missing on token — skipping field validation.")
            return
        r.raise_for_status()
        tables = r.json().get("tables", [])
        target = next((t for t in tables if t["name"] == AIRTABLE_TABLE), None)
        if target is None:
            names = [t["name"] for t in tables]
            fail(f"Table '{AIRTABLE_TABLE}' not found. Tables in base: {names}")

        existing = {f["name"] for f in target.get("fields", [])}
        missing  = [f for f in REQUIRED_FIELDS if f not in existing]
        if missing:
            fail(f"Missing fields in Airtable table: {missing}\nAdd them manually (see setup guide).")
        ok(f"All {len(REQUIRED_FIELDS)} required fields present: {REQUIRED_FIELDS}")
    except httpx.HTTPStatusError as exc:
        fail(f"Schema API error {exc.response.status_code}: {exc.response.text}")


def step_insert_test_record() -> str:
    print("\n[Step 4a] Verifying read access (data.records:read)...")
    try:
        r = httpx.get(f"{BASE_URL}?maxRecords=1", headers=HEADERS, timeout=15)
        if r.status_code == 200:
            ok("Read access confirmed (data.records:read scope is present).")
        elif r.status_code == 403:
            fail(
                "Token is missing 'data.records:read' scope.\n"
                "  Fix: Airtable → Developer Hub → Personal access tokens\n"
                "       → Edit token → add 'data.records:read' scope → Save."
            )
        elif r.status_code == 404:
            fail(
                f"Table '{AIRTABLE_TABLE}' not found under base '{AIRTABLE_BASE_ID}'.\n"
                "  Fix: Confirm the exact table name in Airtable matches AIRTABLE_TABLE_NAME in .env."
            )
        else:
            fail(f"Unexpected read error ({r.status_code}): {r.text}")
    except httpx.RequestError as exc:
        fail(f"Network error during read check: {exc}")

    print("\n[Step 4b] Inserting a test record (data.records:write)...")
    test_id = f"validate-{uuid.uuid4().hex[:8]}"
    payload = {
        "fields": {
            "Call_ID":         test_id,
            "Prospect_Name":   "Airtable Validator",
            "Transcript":      "This is an automated validation record.",
            "Recording_URL":   "",
            "Upsell_Detected": False,
            "Email_Draft":     "Validation email draft.",
            "Coach_Score":     5,
        }
    }
    try:
        r = httpx.post(BASE_URL, headers=HEADERS, json=payload, timeout=15)
        if r.status_code == 200:
            record_id = r.json().get("id", "")
            ok(f"Write access confirmed. Test record inserted. Airtable record ID: {record_id}")
            return record_id
        elif r.status_code == 403:
            fail(
                "Token is missing 'data.records:write' scope — read works but write is blocked.\n\n"
                "  HOW TO FIX:\n"
                "  1. Go to https://airtable.com\n"
                "  2. Click your profile icon (top-right) → 'Developer Hub'\n"
                "  3. Click 'Personal access tokens'\n"
                "  4. Click your token name → 'Edit'\n"
                "  5. Under 'Scopes', add: data.records:write\n"
                "  6. Click 'Save'\n"
                "  NOTE: If 'Edit' is unavailable, delete the token and create a new one\n"
                "        with all 3 scopes: data.records:read, data.records:write, schema.bases:read\n"
                "        Then update AIRTABLE_API_KEY in .env and secrets.toml with the new token."
            )
        elif r.status_code == 422:
            fail(f"Field type mismatch — a field type in Airtable doesn't match what the app sends.\nDetail: {r.text}")
        elif r.status_code == 404:
            fail(f"Table not found during insert. Check AIRTABLE_BASE_ID and AIRTABLE_TABLE_NAME.\nDetail: {r.text}")
        else:
            fail(f"Insert failed ({r.status_code}): {r.text}")
    except httpx.RequestError as exc:
        fail(f"Network error during insert: {exc}")
    return ""


def step_delete_test_record(record_id: str) -> None:
    print("\n[Step 5] Cleaning up — deleting test record...")
    if not record_id:
        warn("No record ID to delete — skipping cleanup.")
        return
    delete_url = f"https://api.airtable.com/v0/{AIRTABLE_BASE_ID}/{AIRTABLE_TABLE}/{record_id}"
    try:
        r = httpx.delete(delete_url, headers=HEADERS, timeout=10)
        if r.status_code == 200:
            ok(f"Test record {record_id} deleted successfully.")
        else:
            warn(f"Could not delete test record ({r.status_code}): {r.text}")
    except httpx.RequestError as exc:
        warn(f"Network error during delete: {exc}")


def step_check_secrets_toml() -> None:
    print("\n[Step 6] Checking .streamlit/secrets.toml...")
    toml_path = ".streamlit/secrets.toml"
    if not os.path.exists(toml_path):
        fail(f"'{toml_path}' not found. Create it (see setup guide).")
    content = open(toml_path).read()
    if "pat_xxxxxxxxxxxxxxxxx" in content:
        fail("secrets.toml still has placeholder token. Replace with your real pat_ token.")
    if "appxxxxxxxxxxxxxxxx" in content:
        fail("secrets.toml still has placeholder base_id. Replace with your real app... base ID.")
    ok("secrets.toml looks configured (no placeholder values detected).")


# ── main ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("  Airtable Setup Validator — Intelligent Sales Rep")
    print("=" * 60)

    step_check_env()
    step_check_token()
    step_check_table_fields()
    record_id = step_insert_test_record()
    step_delete_test_record(record_id)
    step_check_secrets_toml()

    print("\n" + "=" * 60)
    print("  All checks passed. Airtable is correctly configured!")
    print("  You can now run the application.")
    print("=" * 60 + "\n")
