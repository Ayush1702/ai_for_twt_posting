"""
agent/run.py  —  Manual trigger for draft generation
Use this if you don't want to rely on the scheduler,
or to test the pipeline without running the full web server.

Usage:
    python -m agent.run
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from dotenv import load_dotenv
load_dotenv()

from agent.drafter import process_pending_events

if __name__ == "__main__":
    print("=" * 55)
    print("  X Agent — Manual Draft Generation Run")
    print("=" * 55)
    found = False
    for ev, drafts in process_pending_events():
        found = True
        print(f"\n📣  Event: {ev['event_name']}")
        print(f"    ID:    {ev['event_id']}")
        print("\n── DRAFT 1 ──────────────────────────────────────")
        print(drafts[0])
        print("\n── DRAFT 2 ──────────────────────────────────────")
        print(drafts[1])
        print("\n── DRAFT 3 ──────────────────────────────────────")
        print(drafts[2])
        print("\n✅  Drafts saved to events.xlsx — status → draft_sent")
        print(f"    Open the approval UI to review: http://localhost:5050/event/{ev['event_id']}")
    if not found:
        print("\nNo pending events found in events.xlsx.")
        print("Set status = 'pending' on any row to queue it for drafting.")
