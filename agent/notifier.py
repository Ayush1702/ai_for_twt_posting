"""
agent/notifier.py
Sends email approval-request notifications when new drafts are ready.
Uses SMTP (Gmail-compatible) or SendGrid.

Add to .env:
  NOTIFY_EMAIL_TO=you@example.com
  SMTP_HOST=smtp.gmail.com
  SMTP_PORT=587
  SMTP_USER=your@gmail.com
  SMTP_PASS=your_app_password     # Gmail: use App Password, not account password
  APP_BASE_URL=http://localhost:5050
"""

import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText


def _build_email_html(event: dict, drafts: list[str]) -> str:
    app_url = os.getenv("APP_BASE_URL", "http://localhost:5050")
    review_url = f"{app_url}/event/{event['event_id']}"

    def draft_block(n, text):
        char_count = len(text)
        color = "#00ba7c" if char_count <= 255 else "#ffd166" if char_count <= 280 else "#ef4444"
        return f"""
        <div style="background:#0f1119;border:1px solid #1f2436;border-radius:8px;padding:16px;margin-bottom:12px;">
          <div style="font-family:monospace;font-size:11px;color:#6b7280;margin-bottom:8px;">
            DRAFT {n} &nbsp;·&nbsp; <span style="color:{color}">{char_count} chars</span>
          </div>
          <div style="font-size:14px;color:#dde1ea;line-height:1.6;white-space:pre-wrap;">{text}</div>
        </div>"""

    drafts_html = "".join(draft_block(i+1, d) for i, d in enumerate(drafts))

    return f"""
<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"></head>
<body style="background:#07080f;color:#dde1ea;font-family:'Segoe UI',sans-serif;padding:0;margin:0;">
  <div style="max-width:640px;margin:0 auto;padding:32px 24px;">

    <div style="margin-bottom:24px;">
      <div style="font-family:monospace;font-size:11px;color:#1d9bf0;letter-spacing:0.1em;text-transform:uppercase;margin-bottom:6px;">
        X AGENT · APPROVAL REQUIRED
      </div>
      <h1 style="font-size:22px;font-weight:800;color:#ffffff;margin:0 0 6px;">
        {event['event_name']}
      </h1>
      <div style="font-size:13px;color:#6b7280;">
        📅 {event['event_date']} &nbsp;·&nbsp;
        🕕 {event['event_time']} &nbsp;·&nbsp;
        📍 {event['venue']}, {event['city']}
      </div>
      <div style="font-size:13px;color:#6b7280;margin-top:4px;">
        🎤 {event['speaker_name']} — {event['speaker_title']}
      </div>
    </div>

    <div style="background:#0f1119;border:1px solid #1f2436;border-radius:8px;padding:16px;margin-bottom:24px;">
      <div style="font-family:monospace;font-size:10px;color:#6b7280;margin-bottom:6px;">EVENT DESCRIPTION</div>
      <p style="font-size:13px;color:#dde1ea;line-height:1.6;margin:0;">{event['event_description']}</p>
    </div>

    <div style="margin-bottom:24px;">
      <div style="font-family:monospace;font-size:11px;color:#1d9bf0;letter-spacing:0.1em;text-transform:uppercase;margin-bottom:12px;">
        AI-GENERATED DRAFTS
      </div>
      {drafts_html}
    </div>

    <div style="text-align:center;margin-bottom:24px;">
      <a href="{review_url}"
         style="display:inline-block;background:#00ba7c;color:#000000;font-family:monospace;
                font-size:13px;font-weight:700;padding:12px 28px;border-radius:7px;
                text-decoration:none;letter-spacing:0.05em;">
        ✅ Review &amp; Approve →
      </a>
    </div>

    <div style="border-top:1px solid #1f2436;padding-top:16px;font-family:monospace;font-size:11px;color:#6b7280;text-align:center;">
      X Agent · {event['event_id']} · Scheduled post: {event.get('post_schedule', 'TBD')}
    </div>
  </div>
</body>
</html>"""


def send_approval_email(event: dict, drafts: list[str]) -> bool:
    """
    Send an HTML approval email for the given event and its drafts.
    Returns True on success, False on failure.
    """
    to_addr   = os.getenv("NOTIFY_EMAIL_TO")
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", 587))
    smtp_user = os.getenv("SMTP_USER")
    smtp_pass = os.getenv("SMTP_PASS")

    if not all([to_addr, smtp_user, smtp_pass]):
        print("[Notifier] Email not configured (NOTIFY_EMAIL_TO / SMTP_USER / SMTP_PASS missing) — skipping.")
        return False

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"[X Agent] Approval needed: {event['event_name']}"
    msg["From"]    = smtp_user
    msg["To"]      = to_addr

    # Plain text fallback
    plain = (
        f"Approval needed for: {event['event_name']}\n"
        f"Event ID: {event['event_id']}\n\n"
        + "\n\n---\n\n".join(f"DRAFT {i+1}:\n{d}" for i, d in enumerate(drafts))
        + f"\n\nReview at: {os.getenv('APP_BASE_URL','http://localhost:5050')}/event/{event['event_id']}"
    )

    msg.attach(MIMEText(plain, "plain"))
    msg.attach(MIMEText(_build_email_html(event, drafts), "html"))

    try:
        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.ehlo()
            server.starttls()
            server.login(smtp_user, smtp_pass)
            server.sendmail(smtp_user, to_addr, msg.as_string())
        print(f"[Notifier] ✅ Approval email sent to {to_addr} for {event['event_id']}")
        return True
    except Exception as e:
        print(f"[Notifier] ❌ Email send failed: {e}")
        return False


def send_posted_confirmation(event: dict, tweet_id: str) -> bool:
    """Send a confirmation email after a tweet is successfully posted."""
    to_addr   = os.getenv("NOTIFY_EMAIL_TO")
    smtp_user = os.getenv("SMTP_USER")
    smtp_pass = os.getenv("SMTP_PASS")
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", 587))

    if not all([to_addr, smtp_user, smtp_pass]):
        return False

    tweet_url = f"https://x.com/i/web/status/{tweet_id}"
    html = f"""
<!DOCTYPE html><html><body style="background:#07080f;font-family:'Segoe UI',sans-serif;padding:32px 24px;max-width:600px;margin:0 auto;">
  <div style="font-family:monospace;font-size:11px;color:#1d9bf0;margin-bottom:8px;">X AGENT · TWEET POSTED ✅</div>
  <h2 style="color:#fff;margin:0 0 12px;">{event['event_name']}</h2>
  <div style="background:#0f1119;border:1px solid #1f2436;border-radius:8px;padding:16px;margin-bottom:20px;">
    <p style="color:#dde1ea;font-size:13px;white-space:pre-wrap;line-height:1.6;">{event.get('approved_draft','')}</p>
  </div>
  <a href="{tweet_url}" style="display:inline-block;background:#1d9bf0;color:#fff;font-family:monospace;font-size:13px;padding:10px 24px;border-radius:6px;text-decoration:none;">View on X →</a>
  <p style="color:#6b7280;font-family:monospace;font-size:11px;margin-top:20px;">Tweet ID: {tweet_id}</p>
</body></html>"""

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"[X Agent] ✅ Posted: {event['event_name']}"
    msg["From"]    = smtp_user
    msg["To"]      = to_addr
    msg.attach(MIMEText(f"Tweet posted! View at {tweet_url}", "plain"))
    msg.attach(MIMEText(html, "html"))

    try:
        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.ehlo(); server.starttls()
            server.login(smtp_user, smtp_pass)
            server.sendmail(smtp_user, to_addr, msg.as_string())
        print(f"[Notifier] ✅ Confirmation email sent for tweet {tweet_id}")
        return True
    except Exception as e:
        print(f"[Notifier] ❌ Confirmation email failed: {e}")
        return False
