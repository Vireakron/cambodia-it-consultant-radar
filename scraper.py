import os
import re
import sqlite3
from xml.etree import ElementTree as ET

try:
    import requests
except ImportError:
    requests = None

try:
    from bs4 import BeautifulSoup
except ImportError:
    BeautifulSoup = None

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}

KEYWORDS = [
    "rfp", "bid", "quotation", "consultant",
    "developer", "software", "system", "analyst", "it"
]

def init_db(db_path="jobs.db"):
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE IF NOT EXISTS seen_jobs (url TEXT PRIMARY KEY)")
    conn.commit()
    return conn

def fetch_bongthom_listings():
    """
    Fetches listings from BongThom.
    Tries the official RSS feed first (most reliable for non-JS scrapers since
    job_list.html is a React SPA), falls back to the JSON API endpoint, and
    then falls back to static HTML scraping.
    """
    if requests is None:
        raise ImportError("The 'requests' package is required to fetch listings. Run: pip install -r requirements.txt")

    items = []

    # Strategy 1: Official RSS feed (reliable public feed with all active postings)
    rss_url = "https://www.bongthom.com/rss.xml"
    try:
        response = requests.get(rss_url, headers=HEADERS, timeout=15)
        if response.status_code == 200:
            parsed = False
            if BeautifulSoup is not None:
                try:
                    soup = BeautifulSoup(response.text, "lxml-xml")
                    xml_items = soup.find_all("item")
                    if not xml_items:
                        soup = BeautifulSoup(response.text, "html.parser")
                        xml_items = soup.find_all("item")

                    for item in xml_items:
                        title_el = item.find("title")
                        link_el = item.find("link")
                        if title_el and link_el:
                            title = title_el.get_text(strip=True)
                            href = link_el.get_text(strip=True)
                            if title and href:
                                items.append({"title": title, "url": href})
                    if items:
                        parsed = True
                except Exception:
                    parsed = False

            if not parsed:
                # ElementTree fallback from Python standard library
                root = ET.fromstring(response.content)
                for item in root.findall(".//item"):
                    title_el = item.find("title")
                    link_el = item.find("link")
                    if title_el is not None and link_el is not None:
                        title = (title_el.text or "").strip()
                        href = (link_el.text or "").strip()
                        if title and href:
                            items.append({"title": title, "url": href})
    except Exception as e:
        print(f"Warning: RSS feed fetch failed: {e}")

    # Strategy 2: Direct HTML scraping of job_list.html
    if not items and BeautifulSoup is not None:
        try:
            url = "https://www.bongthom.com/job_list.html?lang=en"
            response = requests.get(url, headers=HEADERS, timeout=15)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, "lxml")
            for link in soup.select('a[href*="/job_detail/"]'):
                title = link.get_text(strip=True)
                href = link.get("href")

                if not title or not href:
                    continue

                full_url = href if href.startswith("http") else f"https://www.bongthom.com{href}"
                items.append({"title": title, "url": full_url})
        except Exception as e:
            print(f"Warning: HTML scraping failed: {e}")

    # Strategy 3: JSON API endpoint
    if not items:
        try:
            api_url = "https://www.bongthom.com/Job_Controller/get_all"
            response = requests.get(api_url, headers=HEADERS, timeout=15)
            if response.status_code == 200:
                data = response.json()
                for job in data.get("data", []):
                    title = job.get("title")
                    job_id = job.get("id") or job.get("btdc_id")
                    if title and job_id:
                        items.append({
                            "title": title.strip(),
                            "url": f"https://www.bongthom.com/job_detail/view_detail_{job_id}.html"
                        })
        except Exception as e:
            print(f"Warning: JSON API fetch failed: {e}")

    return items

def is_matching_keyword(title, keywords=KEYWORDS):
    """
    Checks if a job title matches any keyword.
    Uses regex word boundary for short abbreviations (<= 2 chars like 'it')
    to avoid false positives on words like 'Credit', 'Community', 'Position'.
    Uses substring matching for other terms.
    """
    title_lower = title.lower()
    for kw in keywords:
        kw_lower = kw.lower()
        if len(kw_lower) <= 2:
            if re.search(rf"\b{re.escape(kw_lower)}\b", title_lower):
                return True
        else:
            if kw_lower in title_lower:
                return True
    return False

def filter_new_matches(listings, conn):
    new_matches = []
    cursor = conn.cursor()

    for job in listings:
        if is_matching_keyword(job["title"]):
            cursor.execute("SELECT 1 FROM seen_jobs WHERE url = ?", (job["url"],))
            if not cursor.fetchone():
                cursor.execute("INSERT INTO seen_jobs VALUES (?)", (job["url"],))
                new_matches.append(job)

    conn.commit()
    return new_matches

def send_telegram(bot_token, chat_id, jobs):
    if not jobs or not bot_token or not chat_id:
        print(f"Found {len(jobs)} matches. Telegram alert skipped (missing token/chat_id or empty list).")
        return

    if requests is None:
        raise ImportError("The 'requests' package is required to send Telegram alerts.")

    # Chunk messages if list is long to stay well under Telegram's 4096 character limit
    MAX_MESSAGE_LENGTH = 3800
    header = f"🔔 *Cambodia Project Opportunities ({len(jobs)} new)*\n\n"
    current_body = header
    messages = []

    for j in jobs:
        clean_title = (
            j["title"]
            .replace("[", "\\[")
            .replace("]", "\\]")
            .replace("*", "\\*")
            .replace("_", "\\_")
        )
        line = f"• [{clean_title}]({j['url']})\n"

        if len(current_body) + len(line) > MAX_MESSAGE_LENGTH:
            messages.append(current_body.strip())
            current_body = f"🔔 *Cambodia Project Opportunities (Continued)*\n\n{line}"
        else:
            current_body += line

    if current_body.strip():
        messages.append(current_body.strip())

    for msg in messages:
        payload = {
            "chat_id": chat_id,
            "text": msg,
            "parse_mode": "Markdown",
            "disable_web_page_preview": True,
        }
        resp = requests.post(f"https://api.telegram.org/bot{bot_token}/sendMessage", json=payload, timeout=10)
        resp.raise_for_status()

    print(f"Telegram notification dispatched successfully ({len(messages)} message(s)).")

def fetch_all_listings():
    """
    Collects opportunity and project listings from Cambodian portals.
    Currently aggregates BongThom, with extensible architecture for adding
    additional Cambodian procurement, government, and NGO project sources.
    """
    all_listings = []
    bongthom_items = fetch_bongthom_listings()
    all_listings.extend(bongthom_items)
    return all_listings

def main():
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")

    conn = init_db()
    print("Fetching listings...")
    listings = fetch_all_listings()
    print(f"Total listings fetched: {len(listings)}")
    
    new_jobs = filter_new_matches(listings, conn)
    print(f"New matching jobs: {len(new_jobs)}")

    send_telegram(token, chat_id, new_jobs)
    conn.close()

if __name__ == "__main__":
    main()
