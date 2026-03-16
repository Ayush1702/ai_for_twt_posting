"""
Creates the events.xlsx repository with the dummy BLR tech talk event.
Run once to initialize: python create_excel.py
"""
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side, GradientFill
from openpyxl.utils import get_column_letter

wb = Workbook()
ws = wb.active
ws.title = "Events"

# ── Define columns ──────────────────────────────────────────────────────────
headers = [
    "event_id", "event_name", "speaker_name", "speaker_title",
    "event_description", "event_date", "event_time", "venue",
    "venue_address", "city", "registration_link", "hashtags",
    "tone", "post_schedule", "status", "draft_1", "draft_2",
    "draft_3", "approved_draft", "tweet_id", "notes"
]

col_widths = {
    "event_id": 14, "event_name": 30, "speaker_name": 20,
    "speaker_title": 25, "event_description": 50, "event_date": 14,
    "event_time": 16, "venue": 25, "venue_address": 35, "city": 12,
    "registration_link": 40, "hashtags": 30, "tone": 14,
    "post_schedule": 20, "status": 14, "draft_1": 50,
    "draft_2": 50, "draft_3": 50, "approved_draft": 50,
    "tweet_id": 20, "notes": 30
}

# ── Header styling ──────────────────────────────────────────────────────────
header_fill = PatternFill("solid", start_color="1A1A2E")
header_font = Font(bold=True, color="E94560", name="Arial", size=10)
center = Alignment(horizontal="center", vertical="center", wrap_text=True)

thin = Side(border_style="thin", color="333333")
border = Border(left=thin, right=thin, top=thin, bottom=thin)

for col_idx, col_name in enumerate(headers, 1):
    cell = ws.cell(row=1, column=col_idx, value=col_name)
    cell.font = header_font
    cell.fill = header_fill
    cell.alignment = center
    cell.border = border
    ws.column_dimensions[get_column_letter(col_idx)].width = col_widths.get(col_name, 18)

ws.row_dimensions[1].height = 32

# ── Dummy event row ─────────────────────────────────────────────────────────
event_row = [
    "EVT-2026-001",
    "The Future of AI in Product — A Tech Talk",
    "Arjun Mehta",
    "CEO, NeuralStack Technologies",
    (
        "Join us for an evening of deep conversations on how AI is reshaping "
        "product development, from zero-to-one ideation to scaling intelligent "
        "systems. Arjun Mehta, CEO of NeuralStack Technologies, will share real "
        "war stories, hard lessons, and his vision for the next wave of AI-native "
        "products. Open Q&A to follow. Light snacks & networking included."
    ),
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

data_fill = PatternFill("solid", start_color="0F0F23")
alt_fill  = PatternFill("solid", start_color="12122B")
data_font = Font(name="Arial", size=10, color="C8C8D4")

for col_idx, value in enumerate(event_row, 1):
    cell = ws.cell(row=2, column=col_idx, value=value)
    cell.fill = data_fill
    cell.font = data_font
    cell.alignment = Alignment(vertical="top", wrap_text=True)
    cell.border = border

ws.row_dimensions[2].height = 80

# ── Instructions sheet ──────────────────────────────────────────────────────
inst = wb.create_sheet("Instructions")
inst_data = [
    ["FIELD", "HOW TO FILL", "EXAMPLE"],
    ["event_id",        "Unique ID. Format: EVT-YYYY-NNN",                "EVT-2026-002"],
    ["event_name",      "Full title of the event",                         "AI Summit 2026"],
    ["speaker_name",    "Full name of the main speaker",                   "Priya Sharma"],
    ["speaker_title",   "Speaker's role & company",                        "CTO, DeepMind India"],
    ["event_description","200-400 char summary of the event",              "An evening of..."],
    ["event_date",      "ISO format: YYYY-MM-DD",                          "2026-05-10"],
    ["event_time",      "Include timezone",                                "7:00 PM – 9:00 PM IST"],
    ["venue",           "Short venue name",                                "91Springboard HSR"],
    ["venue_address",   "Full street address",                             "5th Floor, HSR Layout..."],
    ["city",            "City name",                                       "Bengaluru"],
    ["registration_link","Google Forms or Eventbrite link",                "https://forms.gle/xxx"],
    ["hashtags",        "Space-separated hashtags for the tweet",          "#TechTalk #BLR"],
    ["tone",            "professional / hype / casual",                    "hype"],
    ["post_schedule",   "When the agent should post. YYYY-MM-DD HH:MM:SS","2026-05-07 09:00:00"],
    ["status",          "DO NOT EDIT — managed by the agent",              "pending"],
    ["draft_1/2/3",     "DO NOT EDIT — filled by agent",                  "(auto-filled)"],
    ["approved_draft",  "DO NOT EDIT — filled after approval",             "(auto-filled)"],
    ["tweet_id",        "DO NOT EDIT — filled after posting",              "(auto-filled)"],
    ["notes",           "Any extra instructions for the AI",               "Mention free food!"],
]

inst_hdr = PatternFill("solid", start_color="1A1A2E")
for r, row in enumerate(inst_data, 1):
    for c, val in enumerate(row, 1):
        cell = inst.cell(row=r, column=c, value=val)
        if r == 1:
            cell.font = Font(bold=True, color="E94560", name="Arial", size=10)
            cell.fill = inst_hdr
        else:
            cell.font = Font(name="Arial", size=10)
        cell.alignment = Alignment(wrap_text=True, vertical="top")

inst.column_dimensions["A"].width = 22
inst.column_dimensions["B"].width = 45
inst.column_dimensions["C"].width = 30

wb.save("events.xlsx")
print("✅  events.xlsx created successfully")
