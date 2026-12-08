# Cambodia IT Consultant Radar

An automated Python radar that monitors Cambodian IT consultancies, software development requirements, ICT/ITC advisory contracts, tech tenders, bids, and RFPs, dispatching instant notifications directly to Telegram.

---

## Key Features

- **Automated Daily Monitoring**: Runs automatically every morning at 08:00 AM ICT (01:00 UTC) using GitHub Actions, or manually via `workflow_dispatch`.
- **Integrated Multi-Portal Aggregator**: Automatically aggregates and scrapes IT opportunities and consultancies across 7 major Cambodian and international portals:
  - **BongThom** (`bongthom.com`) - General, corporate, and NGO postings (RSS XML + HTML + JSON API).
  - **ReliefWeb Cambodia** (`reliefweb.int`) - Official UN & international NGO consultancies, tenders, and TORs.
  - **CCC Cambodia** (`ccc-cambodia.org`) - Cooperation Committee for Cambodia civil society RFPs, consultancies, and grants.
  - **JobNet Cambodia** (`jobnet.com.kh`) - Corporate IT, software engineering, and web development vacancies.
  - **UNDP Procurement Notices** (`procurement-notices.undp.org`) - UNDP RFPs, RFQs, and consultancies for Cambodia.
  - **UNGM** (`ungm.org`) - UN Global Marketplace tenders tagged for Cambodia.
  - **World Bank** (`search.worldbank.org`) - Bank-financed tenders and consultant expressions of interest for Cambodia (contract awards are skipped).
- **Smart IT & Consultancy Filtering**:
  - Focuses strictly on the **IT Field**, **Freelancer / Website Projects**, and **ICT / ITC / Digital Consultants**.
  - Employs regex word-boundary matching for short acronyms (`\bit\b`, `\bict\b`, `\bitc\b`) so terms like "IT" do not produce false positives on unrelated words like "Credit", "Community", or "Position".
  - Automatically filters out non-IT bids (e.g. vehicles, motorcycles, daycare supplies) and non-IT consultancies (e.g. tree nurseries, eye health, gender equality).
- **Interactive Web Dashboard UI**: Flask-based web interface (`app.py` / `passenger_wsgi.py` / `python3 scraper.py --ui`) ready for local use or cPanel Passenger hosting—no Telegram required to access. Includes live multi-portal scanning, real-time search & keyword/portal filtering, shortlisting & proposal notes, dry-run preview, live title-filter tester, optional Telegram dispatch, scan history, and `.txt`/`.csv`/`.json` export.
- **Duplicate Prevention**: Tracks seen project URLs in a lightweight SQLite database (`jobs.db`) committed automatically back to the repository after each run.
- **Telegram Notifications**: Dispatches neatly formatted Markdown alerts with direct links, automatic message batching/chunking to adhere to Telegram's 4,096 character limit, and clean error handling.

---

## Project Structure

```plaintext
cambodia-it-consultant-radar/
├── .github/
│   └── workflows/
│       └── daily_check.yml   # GitHub Actions scheduled workflow
├── ui/
│   ├── index.html            # Web dashboard markup
│   ├── styles.css            # Responsive dark/light theme styles
│   └── app.js                # Interactive dashboard client
├── app.py                    # Flask Web UI server & REST API
├── passenger_wsgi.py         # cPanel Phusion Passenger WSGI entry point
├── scraper.py                # Core scraper, filtering, and Telegram notifier
├── test_scraper.py           # Core scraper unit test suite
├── test_ui.py                # Web UI & API unit test suite
├── requirements.txt          # Python dependencies
├── jobs.db                   # SQLite database tracking seen URLs & opportunities
├── .gitignore                # Git ignore rules
└── README.md                 # Project documentation
```

---

## Getting Started Locally

### 1. Clone the repository

```bash
git clone <your-repo-url>
cd cambodia-it-consultant-radar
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

> **Note:** If `TELEGRAM_BOT_TOKEN` or `TELEGRAM_CHAT_ID` are omitted, the scraper will still run, fetch listings, update `jobs.db`, and print a summary to stdout without raising an error.

### 5. Launch the Web UI Dashboard

Start the Flask web interface locally (no Telegram configuration required to access):

```bash
# Launch the dashboard (automatically opens http://127.0.0.1:8080 in your browser)
python3 app.py

# Or launch via scraper.py
python3 scraper.py --ui

# Custom port / skip auto-opening browser
python3 app.py --port 8090 --no-browser
```

#### Hosting on cPanel / Daun Penh Cloud (Passenger WSGI)

This repository includes [`passenger_wsgi.py`](passenger_wsgi.py) (`application` WSGI entry point) and `flask` in [`requirements.txt`](requirements.txt) for cPanel Application Manager / Phusion Passenger:
- **Application startup file**: `passenger_wsgi.py`
- **Application Entry point**: `application`
- **Dependencies**: Install via `pip install -r requirements.txt` inside the app's Python virtual environment.
- Supports hosting at either a domain root (`/`) or a subpath (e.g. `/radar`).

From the dashboard you can:
- Run **live** or **dry-run** scans across all 7 portals (or toggle specific portals).
- Search and filter opportunities by **Portal**, **Keyword**, **New / Unread**, **Shortlisted**, or **Dismissed**.
- **Bookmark** opportunities, save personal proposal **notes**, and export filtered views to **TXT**, **CSV**, or **JSON**.
- Test any job title against the keyword & exclusion rules in the **Tools > Filter Tester** drawer.
- Send **Telegram** alerts manually or automatically on live scans, inspect **Scan History**, and reset `seen_jobs`.

### 6. Run the CLI Scraper

```bash
# Run and print new matches to the terminal (automatically saves to matches.txt)
python3 scraper.py

# Display all active matching listings in terminal and save all to matches.txt
python3 scraper.py --all 

# Save matches to a custom text file name
python3 scraper.py --all -o today_bids.txt

# Dry-run: preview matches without saving to jobs.db or alerting Telegram
python3 scraper.py --dry-run
```

> **Automatic File Export**: Matching results are automatically saved to [`matches.txt`](matches.txt) with timestamps, titles, keywords, and links.
>
> **Note on Database**: This project uses **SQLite** ([`jobs.db`](jobs.db)) built directly into Python. You do **not** need to install or run a MySQL server or configure any database credentials.

---

## GitHub Actions Setup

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
   - Select **Daily Cambodia IT Consultant Alerts**.
   - Click **Run workflow**.

---

## Customization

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

## License

MIT License. Feel free to modify and distribute for your own monitoring needs.
