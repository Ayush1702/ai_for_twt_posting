"""
agent/sheets_sync.py
Bidirectional sync between local events.xlsx and a Google Sheet.
The Google Sheet is the source of truth for new events (humans add rows there).
The agent writes status/draft updates back to both.

Setup:
  1. Enable Google Sheets API + Google Drive API in Google Cloud Console
  2. Create a Service Account, download credentials.json
  3. Share the Google Sheet with the service account email (Editor access)
  4. Set GOOGLE_SHEET_ID and GOOGLE_CREDENTIALS_PATH in .env
"""

import os
import json
import openpyxl
from datetime import datetime

EXCEL_PATH = os.path.join(os.path.dirname(__file__), "..", "events.xlsx")

HEADERS = [
    "event_id", "event_name", "speaker_name", "speaker_title",
    "event_description", "event_date", "event_time", "venue",
    "venue_address", "city", "registration_link", "hashtags",
    "tone", "post_schedule", "status", "draft_1", "draft_2",
    "draft_3", "approved_draft", "tweet_id", "notes"
]


def _get_gsheet_client():
    """Return an authenticated gspread client using service account credentials."""
    try:
        import gspread
        from google.oauth2.service_account import Credentials
    except ImportError:
        raise ImportError(
            "Missing packages. Run:\n  pip install gspread google-auth"
        )

    creds_path = os.getenv("GOOGLE_CREDENTIALS_PATH", "credentials.json")
    if not os.path.exists(creds_path):
        raise FileNotFoundError(
            f"Google credentials file not found at: {creds_path}\n"
            "Download it from Google Cloud Console → IAM → Service Accounts → Keys."
        )

    scopes = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = Credentials.from_service_account_file(creds_path, scopes=scopes)
    return gspread.authorize(creds)


def pull_from_gsheets():
    """
    Pull all rows from Google Sheet → overwrite local events.xlsx.
    Call this before the agent runs so it always has the latest events.
    """
    sheet_id   = os.getenv("GOOGLE_SHEET_ID")
    sheet_name = os.getenv("GOOGLE_SHEET_NAME", "Events")

    if not sheet_id:
        print("[SheetsSync] GOOGLE_SHEET_ID not set — skipping pull.")
        return False

    try:
        gc      = _get_gsheet_client()
        sh      = gc.open_by_key(sheet_id)
        ws      = sh.worksheet(sheet_name)
        rows    = ws.get_all_values()        # list of lists, first row = headers

        if not rows:
            print("[SheetsSync] Google Sheet is empty.")
            return False

        # Remap remote headers → local column order
        remote_headers = [h.strip().lower().replace(" ", "_") for h in rows[0]]
        data_rows = rows[1:]

        wb = openpyxl.load_workbook(EXCEL_PATH)
        local_ws = wb["Events"]

        # Clear existing data rows (keep header row 1)
        for row in local_ws.iter_rows(min_row=2, max_row=local_ws.max_row):
            for cell in row:
                cell.value = None

        # Write remote rows into local Excel
        for r_idx, remote_row in enumerate(data_rows, start=2):
            if not any(remote_row):          # skip blank rows
                continue
            row_dict = dict(zip(remote_headers, remote_row))
            for col_name in HEADERS:
                col_idx = HEADERS.index(col_name) + 1
                local_ws.cell(row=r_idx, column=col_idx).value = row_dict.get(col_name, "")

        wb.save(EXCEL_PATH)
        print(f"[SheetsSync] ✅ Pulled {len(data_rows)} row(s) from Google Sheets → events.xlsx")
        return True

    except Exception as e:
        print(f"[SheetsSync] ❌ Pull failed: {e}")
        return False


def push_event_to_gsheets(event_id: str, updates: dict):
    """
    Push a single event's updated fields back to the Google Sheet.
    Called after the agent updates status, drafts, tweet_id, etc.
    """
    sheet_id   = os.getenv("GOOGLE_SHEET_ID")
    sheet_name = os.getenv("GOOGLE_SHEET_NAME", "Events")

    if not sheet_id:
        return  # Google Sheets not configured — silent skip

    try:
        gc = _get_gsheet_client()
        sh = gc.open_by_key(sheet_id)
        ws = sh.worksheet(sheet_name)

        # Find the row with matching event_id (column A = event_id)
        cell = ws.find(event_id, in_column=1)
        if not cell:
            print(f"[SheetsSync] event_id {event_id} not found in Google Sheet.")
            return

        row_num = cell.row

        for field, value in updates.items():
            if field not in HEADERS:
                continue
            col_num = HEADERS.index(field) + 1      # 1-based
            ws.update_cell(row_num, col_num, str(value) if value is not None else "")

        print(f"[SheetsSync] ✅ Pushed updates for {event_id} to Google Sheets")

    except Exception as e:
        print(f"[SheetsSync] ❌ Push failed for {event_id}: {e}")


def setup_gsheet_template():
    """
    Creates the header row + a sample event row in the Google Sheet.
    Run once to bootstrap a blank Google Sheet.
    """
    sheet_id   = os.getenv("GOOGLE_SHEET_ID")
    sheet_name = os.getenv("GOOGLE_SHEET_NAME", "Events")

    if not sheet_id:
        raise ValueError("GOOGLE_SHEET_ID not set in .env")

    gc = _get_gsheet_client()
    sh = gc.open_by_key(sheet_id)

    # Try to get or create the worksheet
    try:
        ws = sh.worksheet(sheet_name)
    except Exception:
        ws = sh.add_worksheet(title=sheet_name, rows=100, cols=len(HEADERS))

    # Write headers
    ws.update("A1", [HEADERS])

    # Write the same sample BLR event
    sample = [
        "EVT-2026-001",
        "The Future of AI in Product — A Tech Talk",
        "Arjun Mehta",
        "CEO, NeuralStack Technologies",
        ("Join us for an evening of deep conversations on how AI is reshaping "
         "product development, from zero-to-one ideation to scaling intelligent "
         "systems. Arjun Mehta, CEO of NeuralStack Technologies, will share real "
         "war stories, hard lessons, and his vision for the next wave of AI-native "
         "products. Open Q&A to follow. Light snacks & networking included."),
        "2026-04-20",
        "6:00 PM – 8:00 PM IST",
        "91Springboard Koramangala",
        "17, 4th Floor, Outer Ring Road, Koramangala, Bengaluru – 560034",
        "Bengaluru",
        "https://forms.gle/REPLACE_WITH_REAL_FORM_LINK",
        "#TechTalkBLR #AIProducts #BengaluruTech #NeuralStack #StartupBLR",
        "hype",
        "2026-04-15 09:00:00",
        "pending",
        "", "", "", "", "", ""
    ]
    ws.update("A2", [sample])

    print(f"[SheetsSync] ✅ Google Sheet '{sheet_name}' set up with headers + sample event.")
    print(f"[SheetsSync]    Open: https://docs.google.com/spreadsheets/d/{sheet_id}")


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    import sys

    cmd = sys.argv[1] if len(sys.argv) > 1 else "pull"
    if cmd == "setup":
        setup_gsheet_template()
    elif cmd == "pull":
        pull_from_gsheets()
    else:
        print("Usage: python -m agent.sheets_sync [pull|setup]")
