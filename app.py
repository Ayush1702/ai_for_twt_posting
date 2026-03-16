"""
app.py  —  Approval Web UI + Scheduler
Run with:  python app.py
"""
import os, json
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, jsonify
from dotenv import load_dotenv
import openpyxl

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-change-me")

EXCEL_PATH = "events.xlsx"

COL = {
    "event_id": 1, "event_name": 2, "speaker_name": 3, "speaker_title": 4,
    "event_description": 5, "event_date": 6, "event_time": 7, "venue": 8,
    "venue_address": 9, "city": 10, "registration_link": 11, "hashtags": 12,
    "tone": 13, "post_schedule": 14, "status": 15, "draft_1": 16,
    "draft_2": 17, "draft_3": 18, "approved_draft": 19, "tweet_id": 20, "notes": 21
}


def load_all_events():
    wb = openpyxl.load_workbook(EXCEL_PATH)
    ws = wb["Events"]
    events = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        if row[0]:  # skip empty rows
            ev = {k: row[v - 1] for k, v in COL.items()}
            events.append(ev)
    return events


def update_event(event_id: str, updates: dict):
    wb = openpyxl.load_workbook(EXCEL_PATH)
    ws = wb["Events"]
    for row in ws.iter_rows(min_row=2):
        if row[COL["event_id"] - 1].value == event_id:
            for field, value in updates.items():
                row[COL[field] - 1].value = value
            break
    wb.save(EXCEL_PATH)


# ── Routes ───────────────────────────────────────────────────────────────────

@app.route("/")
def dashboard():
    events = load_all_events()
    return render_template("dashboard.html", events=events, now=datetime.now())


@app.route("/event/<event_id>")
def review(event_id):
    events = load_all_events()
    ev = next((e for e in events if e["event_id"] == event_id), None)
    if not ev:
        return "Event not found", 404
    return render_template("review.html", event=ev)


@app.route("/approve", methods=["POST"])
def approve():
    event_id = request.form.get("event_id")
    chosen = request.form.get("chosen_draft")  # "1", "2", or "3"
    custom = request.form.get("custom_text", "").strip()

    events = load_all_events()
    ev = next((e for e in events if e["event_id"] == event_id), None)
    if not ev:
        return "Event not found", 404

    if custom:
        approved_text = custom
    elif chosen in ("1", "2", "3"):
        approved_text = ev[f"draft_{chosen}"]
    else:
        return "No draft selected", 400

    update_event(event_id, {
        "status": "approved",
        "approved_draft": approved_text
    })

    # Immediately post if scheduled time has passed, else scheduler handles it
    post_schedule = ev.get("post_schedule")
    if post_schedule:
        try:
            sched_dt = datetime.fromisoformat(str(post_schedule))
            if sched_dt <= datetime.now():
                _do_post(event_id, approved_text)
        except Exception:
            pass

    return redirect(url_for("dashboard"))


@app.route("/reject", methods=["POST"])
def reject():
    event_id = request.form.get("event_id")
    reason = request.form.get("reason", "No reason given")
    update_event(event_id, {
        "status": "rejected",
        "notes": f"Rejected: {reason}"
    })
    return redirect(url_for("dashboard"))


@app.route("/regenerate/<event_id>", methods=["POST"])
def regenerate(event_id):
    """Reset to pending so the scheduler picks it up again."""
    update_event(event_id, {
        "status": "pending",
        "draft_1": "", "draft_2": "", "draft_3": "",
        "approved_draft": "", "tweet_id": ""
    })
    # Immediately generate new drafts
    try:
        from agent.drafter import read_pending_events, generate_drafts, update_event_row
        events = read_pending_events()
        ev = next((e for e in events if e["event_id"] == event_id), None)
        if ev:
            drafts = generate_drafts(ev)
            update_event_row(event_id, {
                "status": "draft_sent",
                "draft_1": drafts[0],
                "draft_2": drafts[1],
                "draft_3": drafts[2],
            })
    except Exception as e:
        update_event(event_id, {"notes": f"Regen error: {e}"})
    return redirect(url_for("review", event_id=event_id))


@app.route("/post_now/<event_id>", methods=["POST"])
def post_now(event_id):
    """Manually trigger posting of an approved event."""
    events = load_all_events()
    ev = next((e for e in events if e["event_id"] == event_id), None)
    if not ev or ev["status"] != "approved":
        return "Event not approved or not found", 400
    try:
        _do_post(event_id, ev["approved_draft"])
    except Exception as e:
        return f"Post failed: {e}", 500
    return redirect(url_for("dashboard"))


@app.route("/api/events")
def api_events():
    return jsonify(load_all_events())


def _do_post(event_id: str, tweet_text: str):
    from agent.publisher import post_tweet
    post_tweet(event_id, tweet_text)


# ── Scheduler (posts approved tweets at scheduled time) ───────────────────

def start_scheduler():
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        scheduler = BackgroundScheduler()

        def check_and_post():
            events = load_all_events()
            now = datetime.now()
            for ev in events:
                if ev["status"] != "approved":
                    continue
                sched = ev.get("post_schedule")
                if not sched:
                    continue
                try:
                    sched_dt = datetime.fromisoformat(str(sched))
                    if sched_dt <= now:
                        print(f"[Scheduler] Posting scheduled event: {ev['event_id']}")
                        _do_post(ev["event_id"], ev["approved_draft"])
                except Exception as e:
                    print(f"[Scheduler] Error posting {ev['event_id']}: {e}")

        def check_and_draft():
            """Pick up new pending events and generate drafts."""
            try:
                from agent.drafter import process_pending_events
                for ev, drafts in process_pending_events():
                    print(f"[Scheduler] Drafts generated for {ev['event_id']}")
            except Exception as e:
                print(f"[Scheduler] Draft error: {e}")

        scheduler.add_job(check_and_post, "interval", minutes=5, id="poster")
        scheduler.add_job(check_and_draft, "interval", minutes=15, id="drafter")
        scheduler.start()
        print("[Scheduler] ✅ Background scheduler started (checks every 5 min)")
    except ImportError:
        print("[Scheduler] apscheduler not installed — scheduler disabled. Run manually via agent/run.py")


if __name__ == "__main__":
    start_scheduler()
    port = int(os.getenv("FLASK_PORT", 5050))
    print(f"\n🚀  Approval UI running at http://localhost:{port}\n")
    app.run(debug=False, port=port, use_reloader=False)
