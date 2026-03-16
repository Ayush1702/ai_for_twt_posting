"""
setup_check.py
Run this BEFORE starting the app to verify all credentials and dependencies.

Usage:
    python setup_check.py
"""
import os, sys

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    print("❌  python-dotenv not installed. Run: pip install -r requirements.txt")
    sys.exit(1)

PASS  = "✅"
FAIL  = "❌"
WARN  = "⚠️ "
SEP   = "─" * 56

def check(label, condition, detail="", warn_only=False):
    icon = PASS if condition else (WARN if warn_only else FAIL)
    status = "OK" if condition else ("WARN" if warn_only else "MISSING")
    print(f"  {icon}  {label:<35} [{status}]")
    if detail and not condition:
        print(f"       → {detail}")
    return condition or warn_only


def section(title):
    print(f"\n{SEP}")
    print(f"  {title}")
    print(SEP)


all_ok = True

print("\n" + "=" * 56)
print("  X Agent — Setup Check")
print("=" * 56)

# ── Python version ───────────────────────────────────────
section("Python")
ok = sys.version_info >= (3, 10)
check("Python ≥ 3.10", ok, f"Found {sys.version.split()[0]}. Upgrade at python.org.")
if not ok:
    all_ok = False

# ── Required packages ────────────────────────────────────
section("Python Packages")
packages = {
    "flask":       ("flask",         "pip install flask"),
    "openpyxl":    ("openpyxl",      "pip install openpyxl"),
    "requests":    ("requests",      "pip install requests"),
    "dotenv":      ("dotenv",        "pip install python-dotenv"),
    "tweepy":      ("tweepy",        "pip install tweepy",        True),   # warn only
    "apscheduler": ("apscheduler",   "pip install apscheduler",   True),
    "gspread":     ("gspread",       "pip install gspread google-auth", True),
}
for name, info in packages.items():
    mod, install_cmd = info[0], info[1]
    warn_only = info[2] if len(info) > 2 else False
    try:
        __import__(mod)
        check(name, True, warn_only=warn_only)
    except ImportError:
        ok = check(name, False, f"Run: {install_cmd}", warn_only=warn_only)
        if not warn_only:
            all_ok = False

# ── .env file ────────────────────────────────────────────
section(".env File")
env_exists = os.path.exists(".env")
check(".env file exists", env_exists, "Run: cp .env.example .env  then fill in values.")
if not env_exists:
    all_ok = False

# ── Anthropic ────────────────────────────────────────────
section("Anthropic (Claude AI)")
ak = os.getenv("ANTHROPIC_API_KEY", "")
check("ANTHROPIC_API_KEY set",   bool(ak),                         "Set in .env")
check("API key looks valid",     ak.startswith("sk-ant-"),         "Should start with sk-ant-", warn_only=True)

if ak and ak.startswith("sk-ant-"):
    import requests as req
    try:
        r = req.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": ak, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={"model": "claude-haiku-4-5-20251001", "max_tokens": 5, "messages": [{"role": "user", "content": "hi"}]},
            timeout=8
        )
        check("Anthropic API reachable", r.status_code in (200, 400),
              f"HTTP {r.status_code}: {r.text[:120]}")
    except Exception as e:
        check("Anthropic API reachable", False, str(e), warn_only=True)

# ── X (Twitter) ──────────────────────────────────────────
section("X (Twitter) API")
x_vars = ["X_CONSUMER_KEY", "X_CONSUMER_SECRET", "X_ACCESS_TOKEN", "X_ACCESS_TOKEN_SECRET"]
for v in x_vars:
    ok = bool(os.getenv(v))
    check(v, ok, f"Set {v} in .env")
    if not ok:
        all_ok = False

try:
    import tweepy
    ck = os.getenv("X_CONSUMER_KEY", "")
    cs = os.getenv("X_CONSUMER_SECRET", "")
    at = os.getenv("X_ACCESS_TOKEN", "")
    ats = os.getenv("X_ACCESS_TOKEN_SECRET", "")
    if all([ck, cs, at, ats]) and not any(v.startswith("your_") for v in [ck,cs,at,ats]):
        client = tweepy.Client(ck, cs, at, ats)
        me = client.get_me()
        check("X API authentication", bool(me.data), "Could not authenticate with X API.")
    else:
        check("X API authentication", False, "Fill in real X credentials in .env", warn_only=True)
except ImportError:
    check("X API authentication", False, "tweepy not installed", warn_only=True)
except Exception as e:
    check("X API authentication", False, str(e)[:80], warn_only=True)

# ── Google Sheets ────────────────────────────────────────
section("Google Sheets (optional)")
creds_path = os.getenv("GOOGLE_CREDENTIALS_PATH", "credentials.json")
sheet_id   = os.getenv("GOOGLE_SHEET_ID", "")
check("GOOGLE_SHEET_ID set",          bool(sheet_id),            "Set in .env (optional)", warn_only=True)
check("credentials.json exists",      os.path.exists(creds_path), f"Download from Google Cloud → {creds_path}", warn_only=True)

if os.path.exists(creds_path) and sheet_id and not sheet_id.startswith("your_"):
    try:
        import gspread
        from google.oauth2.service_account import Credentials
        scopes = ["https://spreadsheets.google.com/feeds","https://www.googleapis.com/auth/drive"]
        creds = Credentials.from_service_account_file(creds_path, scopes=scopes)
        gc = gspread.authorize(creds)
        sh = gc.open_by_key(sheet_id)
        check("Google Sheets accessible",  True)
    except Exception as e:
        check("Google Sheets accessible", False, str(e)[:100], warn_only=True)

# ── Email ────────────────────────────────────────────────
section("Email Notifications (optional)")
check("NOTIFY_EMAIL_TO set", bool(os.getenv("NOTIFY_EMAIL_TO")), "Set in .env to enable email alerts", warn_only=True)
check("SMTP_USER set",       bool(os.getenv("SMTP_USER")),       "Set in .env to enable email alerts", warn_only=True)
check("SMTP_PASS set",       bool(os.getenv("SMTP_PASS")),       "Set in .env to enable email alerts", warn_only=True)

# ── Local Excel ──────────────────────────────────────────
section("Local Excel Repository")
check("events.xlsx exists",  os.path.exists("events.xlsx"), "Run: python create_excel.py")

# ── Flask config ─────────────────────────────────────────
section("Flask App")
sk = os.getenv("FLASK_SECRET_KEY", "")
check("FLASK_SECRET_KEY set", bool(sk) and sk != "change_this_to_a_random_secret",
      "Generate with: python -c \"import secrets; print(secrets.token_hex(32))\"", warn_only=True)
check("FLASK_PORT set",       bool(os.getenv("FLASK_PORT", "5050")))

# ── Summary ──────────────────────────────────────────────
print(f"\n{'=' * 56}")
if all_ok:
    print("  ✅  All critical checks passed! Run:  python app.py")
else:
    print("  ❌  Some critical checks failed. Fix the items above.")
print("=" * 56 + "\n")
sys.exit(0 if all_ok else 1)
