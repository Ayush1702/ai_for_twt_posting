# 𝕏 Agent — Agentic AI Twitter/X Event Poster

An end-to-end autonomous agent that reads event details from Excel,
generates tweet drafts via Claude AI, routes them through a human
approval web UI, then posts to X (Twitter) on schedule.

---

## 📁 Project Structure

```
xagent/
├── app.py                  # Flask web server (approval UI + scheduler)
├── create_excel.py         # Run once to create events.xlsx
├── setup_check.py          # ← Run this first! Validates all credentials
├── events.xlsx             # Central event repository (auto-created)
├── requirements.txt
├── .env.example            # Copy to .env and fill credentials
├── .gitignore              # Keeps .env + credentials.json out of git
├── credentials.json        # Google service account key (you add this)
└── agent/
    ├── drafter.py          # Reads Excel, calls Claude to draft tweets
    ├── publisher.py        # Posts approved tweets to X via Tweepy
    ├── notifier.py         # Sends approval + confirmation emails
    ├── sheets_sync.py      # Bidirectional Google Sheets ↔ Excel sync
    └── run.py              # CLI: manually trigger draft generation
└── templates/
    ├── dashboard.html       # Event queue overview
    └── review.html          # Per-event draft approval UI
```

---

## 🔑 Credential Setup (Step by Step)

### 1. Copy .env and fill it in
```bash
cp .env.example .env
```

---

### 2. X (Twitter) API Credentials

**Steps:**
1. Go to https://developer.twitter.com/en/portal/dashboard
2. Click **"Create Project"** → give it a name → pick "Making a bot" use case
3. Inside the project, create an **App**
4. Go to **App Settings → User Authentication Settings**:
   - Enable OAuth 1.0a
   - App permissions: **Read and Write**
   - App type: **Web App** (callback URL: `http://localhost:5050`)
5. Go to **Keys and Tokens** tab:
   - Copy **API Key** → `X_CONSUMER_KEY`
   - Copy **API Key Secret** → `X_CONSUMER_SECRET`
   - Click **"Generate"** under Access Token and Secret:
     - Copy **Access Token** → `X_ACCESS_TOKEN`
     - Copy **Access Token Secret** → `X_ACCESS_TOKEN_SECRET`
   - Copy **Bearer Token** → `X_BEARER_TOKEN`

> ⚠️ **Important:** The free Developer tier only allows **1500 tweet reads/month** and **500k write cap**. For regular event posting, upgrade to **Basic ($100/mo)** for much higher rate limits.

---

### 3. Anthropic / Claude API Key

1. Go to https://console.anthropic.com/settings/keys
2. Click **"Create Key"**
3. Copy the key → paste into `ANTHROPIC_API_KEY` in `.env`

---

### 4. Google Sheets (Event Repository)

The agent uses Google Sheets as an alternative to local Excel, with real-time sync for teams.

**Steps to set up the Google Service Account:**

1. Go to https://console.cloud.google.com
2. Create a new project (e.g., "x-agent")
3. In the left menu: **APIs & Services → Library**
   - Search "Google Sheets API" → Enable it
   - Search "Google Drive API" → Enable it
4. Go to **APIs & Services → Credentials**
   - Click **"Create Credentials" → Service Account**
   - Name it "x-agent-service" → Continue → Done
5. Click on the service account email → **Keys tab → Add Key → JSON**
   - Download the JSON file
   - **Rename it to `credentials.json`**
   - **Place it in your `xagent/` project folder**
6. Open your Google Sheet (or create a new one at sheets.google.com)
   - Copy the **Sheet ID** from the URL:
     `https://docs.google.com/spreadsheets/d/`**`THIS_PART`**`/edit`
   - Paste it into `GOOGLE_SHEET_ID` in `.env`
7. In the Google Sheet: **Share → Add the service account email** (from step 4) with **Editor** access

> The service account email looks like: `x-agent-service@your-project.iam.gserviceaccount.com`

---

### 5. Google Forms (Registration Link)

1. Go to https://forms.google.com → Create a new form
2. Add fields: Name, Email, Phone, Company (optional)
3. Click **Share** (top right) → Copy the form link
4. Paste the link into the `registration_link` column of your event row in `events.xlsx`

> 💡 Tip: Use **bit.ly** or another URL shortener to shorten the Google Forms link before pasting — this saves precious tweet characters.

---

## 🚀 Running the System

### Step 1: Install dependencies
```bash
pip install -r requirements.txt
```

### Step 2: Create the event spreadsheet
```bash
python create_excel.py
```
This creates `events.xlsx` with the dummy Bengaluru tech talk event pre-filled.

### Step 3: Fill in your `.env` file with all credentials (see above)

### Step 4: Validate everything is wired up correctly
```bash
python setup_check.py
```
This checks every credential, package, and file before you run anything. Fix any ❌ items it reports.

### Step 5: (Optional) Bootstrap your Google Sheet
```bash
python -m agent.sheets_sync setup
```
This creates the header row + sample event in your Google Sheet automatically.

### Step 6: Start the approval web server
```bash
python app.py
```
Open http://localhost:5050 in your browser.

### Step 7: Generate tweet drafts
Either wait for the scheduler (runs every 15 min), or trigger manually:
```bash
python -m agent.run
```
The agent will: pull latest events from Google Sheets → generate 3 Claude-powered drafts → save to Excel → send you an approval email.

### Step 8: Review & approve in the UI
- Go to http://localhost:5050
- Click **"Review Drafts"** on any event in `draft_sent` status
- Choose a draft (or write your own version in the text box)
- Click **"Approve & Schedule"**

### Step 9: Post
- The scheduler checks every 5 minutes for approved events past their `post_schedule` time
- Or click **"Post Now"** in the UI to publish immediately
- A confirmation email is sent after successful posting

### 5. Email Notifications (optional but recommended)

Approval request emails are sent when drafts are ready. Confirmation emails go out after posting.

**Gmail setup:**
1. Enable 2-Factor Authentication on your Google account
2. Go to [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)
3. Create an App Password for "Mail"
4. Use that 16-character password as `SMTP_PASS` in `.env` — **not** your Gmail password

```
NOTIFY_EMAIL_TO=approver@yourorg.com
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=sender@gmail.com
SMTP_PASS=xxxx xxxx xxxx xxxx     ← 16-char App Password
APP_BASE_URL=http://localhost:5050
```

---

Just open `events.xlsx` and add a new row to the **Events** sheet.
Required fields:
- `event_id` — unique (e.g. EVT-2026-002)
- `event_name`, `speaker_name`, `speaker_title`
- `event_description`
- `event_date` (YYYY-MM-DD), `event_time`, `venue`, `city`
- `registration_link` — your Google Forms URL
- `hashtags` — space-separated
- `tone` — `hype` / `professional` / `casual`
- `post_schedule` — YYYY-MM-DD HH:MM:SS
- `status` — set to `pending`

---

## 🔄 Event Lifecycle

```
pending → draft_sent → approved → posted
                    ↘ rejected  → (reset to pending)
```

---

## 🛡️ Security Notes

- Never commit `.env` or `credentials.json` to Git
- Add both to `.gitignore`
- Rotate X API tokens if compromised at developer.twitter.com
- Google service account keys have no expiry — revoke at console.cloud.google.com if needed
