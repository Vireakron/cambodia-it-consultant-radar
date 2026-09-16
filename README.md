# BongThom Opportunity Scraper 🇰🇭🔔

An automated Python scraper that monitors [BongThom.com](https://www.bongthom.com) (Cambodia's premier job announcements and procurement portal) for career opportunities, consultancies, tenders, bids, and RFPs, dispatching instant notifications directly to Telegram.

---

## 🌟 Key Features

- **Automated Daily Monitoring**: Runs automatically every morning at 08:00 AM ICT (01:00 UTC) using GitHub Actions, or manually via `workflow_dispatch`.
- **Resilient Multi-Source Extraction**: Seamlessly extracts listings from BongThom's official RSS feed (`/rss.xml`), internal JSON API (`/Job_Controller/get_all`), and HTML fallback to ensure 100% reliability with BongThom's Single Page Application (SPA) architecture.
- **Smart Keyword Filtering**:
  - Employs regex word-boundary matching for short acronyms (`\bit\b`) so terms like "IT" do not produce false positives on unrelated words like "Credit", "Community", or "Position".
  - Flexible matching for opportunity keywords: `rfp`, `bid`, `quotation`, `consultant`, `developer`, `software`, `system`, `analyst`, and `it`.
- **Duplicate Prevention**: Tracks seen job URLs in a lightweight SQLite database (`jobs.db`) committed automatically back to the repository after each run.
- **Telegram Notifications**: Dispatches neatly formatted Markdown alerts with direct links, automatic message batching/chunking to adhere to Telegram's 4,096 character limit, and clean error handling.

---

## 📁 Project Structure

```plaintext
bongthom_scraper/
├── .github/
│   └── workflows/
│       └── daily_check.yml   # GitHub Actions scheduled workflow
├── scraper.py                # Core scraper, filtering, and Telegram notifier
├── requirements.txt          # Python dependencies
├── jobs.db                   # SQLite database tracking seen job URLs
├── .gitignore                # Git ignore rules
└── README.md                 # Project documentation
```

---

## 🚀 Getting Started Locally

### 1. Clone the repository

```bash
git clone <your-repo-url>
cd bongthom_scraper
```

### 2. Create a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables (Optional for Dry Run)

Create or export your Telegram bot credentials:

```bash
export TELEGRAM_BOT_TOKEN="your_bot_token_here"
export TELEGRAM_CHAT_ID="your_chat_id_here"
```

> **Note:** If `TELEGRAM_BOT_TOKEN` or `TELEGRAM_CHAT_ID` are omitted, the scraper will still run, fetch jobs, update `jobs.db`, and print a summary to stdout without raising an error.

### 5. Run the Scraper

```bash
python scraper.py
```

---

## 🤖 GitHub Actions Setup

To enable automated daily checks and notifications:

1. **Push this repository to GitHub**.
2. **Configure Secrets**:
   - Go to your GitHub repository: **Settings** > **Secrets and variables** > **Actions**.
   - Click **New repository secret** and add:
     - `TELEGRAM_BOT_TOKEN`: The API token from [@BotFather](https://t.me/BotFather).
     - `TELEGRAM_CHAT_ID`: Your personal Telegram user ID or channel/group ID (e.g. from [@userinfobot](https://t.me/userinfobot)).
3. **Verify Workflow Permissions**:
   - Go to **Settings** > **Actions** > **General**.
   - Under **Workflow permissions**, ensure **Read and write permissions** is selected so GitHub Actions can commit the updated `jobs.db`.
4. **Trigger Manually**:
   - Go to the **Actions** tab.
   - Select **Daily BongThom Alerts**.
   - Click **Run workflow**.

---

## ⚙️ Customization

### Modifying Keywords

Edit the `KEYWORDS` list in [`scraper.py`](scraper.py):

```python
KEYWORDS = [
    "rfp", "bid", "quotation", "consultant",
    "developer", "software", "system", "analyst", "it"
]
```

### Changing Notification Schedule

Edit the cron schedule in [`.github/workflows/daily_check.yml`](.github/workflows/daily_check.yml):

```yaml
on:
  schedule:
    - cron: "0 1 * * *"  # Runs daily at 01:00 UTC (08:00 AM ICT)
  workflow_dispatch:
```

---

## 📄 License

MIT License. Feel free to modify and distribute for your own monitoring needs.
