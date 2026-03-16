"""
agent/publisher.py
Posts approved tweets to X (Twitter) using the v2 API.
"""
import os
from agent.drafter import update_event_row


def get_twitter_client():
    try:
        import tweepy
    except ImportError:
        raise ImportError(
            "tweepy not installed. Run: pip install tweepy"
        )

    required = ["X_CONSUMER_KEY", "X_CONSUMER_SECRET",
                "X_ACCESS_TOKEN", "X_ACCESS_TOKEN_SECRET"]
    missing = [k for k in required if not os.getenv(k)]
    if missing:
        raise ValueError(f"Missing X credentials in .env: {', '.join(missing)}")

    return tweepy.Client(
        consumer_key=os.getenv("X_CONSUMER_KEY"),
        consumer_secret=os.getenv("X_CONSUMER_SECRET"),
        access_token=os.getenv("X_ACCESS_TOKEN"),
        access_token_secret=os.getenv("X_ACCESS_TOKEN_SECRET"),
        wait_on_rate_limit=True
    )


def post_tweet(event_id: str, tweet_text: str) -> str:
    """Post tweet and return tweet ID. Updates Excel on success/failure."""
    client = get_twitter_client()

    try:
        response = client.create_tweet(text=tweet_text)
        tweet_id = str(response.data["id"])
        tweet_url = f"https://x.com/i/web/status/{tweet_id}"

        update_event_row(event_id, {
            "status": "posted",
            "tweet_id": tweet_id,
        })

        # Push to Google Sheets
        try:
            from agent.sheets_sync import push_event_to_gsheets
            push_event_to_gsheets(event_id, {"status": "posted", "tweet_id": tweet_id})
        except Exception as se:
            print(f"[Publisher] Sheets push skipped: {se}")

        # Send confirmation email
        try:
            from agent.drafter import read_pending_events
            import openpyxl, os
            EXCEL_PATH = os.path.join(os.path.dirname(__file__), "..", "events.xlsx")
            from agent.drafter import COL, EXCEL_PATH
            wb = openpyxl.load_workbook(EXCEL_PATH)
            ws = wb["Events"]
            ev = None
            for row in ws.iter_rows(min_row=2, values_only=True):
                if row[COL["event_id"] - 1] == event_id:
                    ev = {k: row[v - 1] for k, v in COL.items()}
                    break
            if ev:
                from agent.notifier import send_posted_confirmation
                send_posted_confirmation(ev, tweet_id)
        except Exception as ne:
            print(f"[Publisher] Confirmation email skipped: {ne}")

        print(f"[Publisher] ✅ Posted tweet {tweet_id} → {tweet_url}")
        return tweet_id

    except Exception as e:
        update_event_row(event_id, {
            "status": "failed",
            "notes": f"Post failed: {str(e)}"
        })
        print(f"[Publisher] ❌ Failed to post for {event_id}: {e}")
        raise
