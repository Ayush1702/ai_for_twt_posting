"""
agent/drafter.py
Reads pending events from events.xlsx and generates tweet drafts via Claude API.
"""
import os, json, re
import openpyxl
from datetime import datetime

# Column index map (1-based, matches create_excel.py headers)
COL = {
    "event_id": 1, "event_name": 2, "speaker_name": 3, "speaker_title": 4,
    "event_description": 5, "event_date": 6, "event_time": 7, "venue": 8,
    "venue_address": 9, "city": 10, "registration_link": 11, "hashtags": 12,
    "tone": 13, "post_schedule": 14, "status": 15, "draft_1": 16,
    "draft_2": 17, "draft_3": 18, "approved_draft": 19, "tweet_id": 20, "notes": 21
}

EXCEL_PATH = os.path.join(os.path.dirname(__file__), "..", "events.xlsx")


def read_pending_events():
    wb = openpyxl.load_workbook(EXCEL_PATH)
    ws = wb["Events"]
    events = []
    for row in ws.iter_rows(min_row=2):
        status = row[COL["status"] - 1].value
        if status == "pending":
            ev = {k: row[v - 1].value for k, v in COL.items()}
            events.append(ev)
    return events


def update_event_row(event_id: str, updates: dict):
    wb = openpyxl.load_workbook(EXCEL_PATH)
    ws = wb["Events"]
    for row in ws.iter_rows(min_row=2):
        if row[COL["event_id"] - 1].value == event_id:
            for field, value in updates.items():
                row[COL[field] - 1].value = value
            break
    wb.save(EXCEL_PATH)


def generate_drafts(event: dict) -> list[str]:
    """Call Claude API to generate 3 tweet drafts for the event."""
    import requests

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise ValueError("ANTHROPIC_API_KEY not set in .env")

    tone_guide = {
        "hype": "exciting, energetic, use emojis, create FOMO",
        "professional": "polished, formal, no emojis, thought-leadership tone",
        "casual": "friendly, conversational, light emojis, approachable"
    }.get(event.get("tone", "hype"), "exciting and engaging")

    notes = event.get("notes") or ""
    notes_line = f"\nExtra instructions: {notes}" if notes else ""

    prompt = f"""You are a social media expert writing tweets for a tech event in India.
Write exactly 3 different tweet drafts for this event. Each must be compelling, under 260 characters (the link adds ~23 chars automatically), and end with the registration link on the last line.

Event details:
- Name: {event['event_name']}
- Speaker: {event['speaker_name']}, {event['speaker_title']}
- Date: {event['event_date']}
- Time: {event['event_time']}
- Venue: {event['venue']}, {event['city']}
- Description: {event['event_description']}
- Registration: {event['registration_link']}
- Hashtags (include all): {event['hashtags']}
- Tone: {tone_guide}{notes_line}

Return ONLY valid JSON in this exact format:
{{"drafts": ["draft 1 text here", "draft 2 text here", "draft 3 text here"]}}

Each draft should feel completely different. Vary the hook, structure and emphasis.
Never exceed 260 chars per draft (not counting the link).
Include the registration link on a new line at the end of each draft.
Always include all provided hashtags."""

    response = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers={
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        },
        json={
            "model": "claude-sonnet-4-20250514",
            "max_tokens": 1000,
            "messages": [{"role": "user", "content": prompt}]
        },
        timeout=30
    )
    response.raise_for_status()
    raw = response.json()["content"][0]["text"]

    # Strip markdown code fences if present
    raw = re.sub(r"```json|```", "", raw).strip()
    data = json.loads(raw)
    drafts = data.get("drafts", [])

    if len(drafts) < 3:
        raise ValueError(f"Claude returned {len(drafts)} drafts, expected 3")

    return drafts[:3]


def process_pending_events():
    """Main entry: read pending events, generate drafts, update Excel + Sheets + email."""
    # Pull latest from Google Sheets first (if configured)
    try:
        from agent.sheets_sync import pull_from_gsheets
        pull_from_gsheets()
    except Exception as e:
        print(f"[Drafter] Sheets pull skipped: {e}")

    events = read_pending_events()
    print(f"[Drafter] Found {len(events)} pending event(s)")

    for ev in events:
        eid = ev["event_id"]
        print(f"[Drafter] Generating drafts for: {eid} — {ev['event_name']}")
        try:
            drafts = generate_drafts(ev)
            field_updates = {
                "status": "draft_sent",
                "draft_1": drafts[0],
                "draft_2": drafts[1],
                "draft_3": drafts[2],
            }
            update_event_row(eid, field_updates)

            # Push status back to Google Sheets
            try:
                from agent.sheets_sync import push_event_to_gsheets
                push_event_to_gsheets(eid, field_updates)
            except Exception as se:
                print(f"[Drafter] Sheets push skipped: {se}")

            # Send approval email notification
            try:
                from agent.notifier import send_approval_email
                send_approval_email(ev, drafts)
            except Exception as ne:
                print(f"[Drafter] Email notification skipped: {ne}")

            print(f"[Drafter] ✅ Drafts saved for {eid}")
            yield ev, drafts
        except Exception as e:
            print(f"[Drafter] ❌ Error for {eid}: {e}")
            update_event_row(eid, {"status": "error", "notes": str(e)})
