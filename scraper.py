import os
import re
import sqlite3
from datetime import datetime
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

# Target filter categories displayed in summary reports
KEYWORDS = [
    "IT (Officer, Specialist, Support, Infrastructure)",
    "Software & Web Developer",
    "Freelancer & Website Projects",
    "ICT / ITC / Digital Consultant",
    "IT Equipment & Tech Bids/RFPs"
]

# Direct IT roles and software / web / freelance keywords
IT_DIRECT_KEYWORDS = [
    "developer", "programmer", "coder", "fullstack", "frontend", "backend",
    "software", "devops", "cloud architect", "cloud engineer",
    "web developer", "web designer", "website", "web portal", "webmaster", "wordpress",
    "mobile app", "android", "flutter", "react native",
    "data analyst", "data engineer", "data scientist", "database administrator", "database",
    "cybersecurity", "information security", "network engineer", "sysadmin", "system administrator", "system analyst",
    "freelance", "freelancer",
    "computer laptop", "laptop", "desktop computer", "it equipment",
    "ព័ត៌មានវិទ្យា"
]

# Short IT acronyms with strict word boundaries (\b...\b)
IT_SHORT_ACRONYMS = ["it", "ict", "itc", "ios", "mis", "erp", "dba"]

# Tech context indicators required when evaluating generic consultants or bids
TECH_CONTEXT = [
    "software", "website", "web", "system", "systems", "digital",
    "digitalisation", "digitalization", "technology", "technical", "database", "cyber",
    "network", "computer", "laptop", "tablet", "server", "telecom", "telecommunications", "automation"
]

CONSULTANT_KEYWORDS = ["consultant", "consultancy", "advisor", "specialist"]
BID_KEYWORDS = ["bid", "bidding", "rfp", "tender", "quotation", "procurement"]

# Obvious non-IT exclusions to eliminate false positives in generic bids or non-tech jobs
NON_IT_EXCLUSIONS = [
    "motorcycle", "truck", "vehicle", "pajero", "paper can", "daycare", "solar roof",
    "tree nursery", "eye health", "ageing policy", "civil work", "gender equality",
    "ecosystem", "occupational safety", "social inclusion", "cooling system"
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
                                items.append({"title": title, "url": href, "source": "BongThom"})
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
                            items.append({"title": title, "url": href, "source": "BongThom"})
    except Exception as e:
        print(f"Warning: BongThom RSS feed fetch failed: {e}")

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
                items.append({"title": title, "url": full_url, "source": "BongThom"})
        except Exception as e:
            print(f"Warning: BongThom HTML scraping failed: {e}")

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
                            "url": f"https://www.bongthom.com/job_detail/view_detail_{job_id}.html",
                            "source": "BongThom"
                        })
        except Exception as e:
            print(f"Warning: BongThom JSON API fetch failed: {e}")

    return items

def fetch_reliefweb_listings():
    """
    Fetches UN and international NGO consultancies, tenders, and job postings in Cambodia from ReliefWeb.
    """
    if requests is None:
        return []
    items = []
    try:
        url = "https://reliefweb.int/jobs/rss.xml?search=Cambodia"
        resp = requests.get(url, headers=HEADERS, timeout=15)
        if resp.status_code == 200:
            root = ET.fromstring(resp.content)
            for it in root.findall(".//item"):
                t_el = it.find("title")
                l_el = it.find("link")
                if t_el is not None and l_el is not None:
                    t = (t_el.text or "").strip()
                    l = (l_el.text or "").strip()
                    if t and l:
                        items.append({"title": t, "url": l, "source": "ReliefWeb"})
    except Exception as e:
        print(f"Warning: ReliefWeb fetch failed: {e}")
    return items

def fetch_ccc_listings():
    """
    Fetches civil society and NGO job announcements, grants, and RFPs from CCC Cambodia.
    """
    if requests is None:
        return []
    items = []
    urls = [
        "https://www.ccc-cambodia.org/en/announcements/jobs",
        "https://www.ccc-cambodia.org/en/announcements/funding-opportunities"
    ]
    for url in urls:
        try:
            resp = requests.get(url, headers=HEADERS, timeout=15)
            if resp.status_code == 200:
                matches = re.findall(
                    r'<a[^>]+href=[\"\'](/en/announcements/[^\"\']+)[\"\'][^>]*>(.*?)</a>',
                    resp.text,
                    re.DOTALL
                )
                for h, t in matches:
                    clean = re.sub(r'<[^>]+>', '', t).strip()
                    if clean and len(clean) > 3 and clean not in ['Job Annoucement', 'Grant Information']:
                        title = clean.split('NGO :')[0].split('Date Post :')[0].strip()
                        full_url = f"https://www.ccc-cambodia.org{h}"
                        if not any(it["url"] == full_url for it in items):
                            items.append({"title": title, "url": full_url, "source": "CCC Cambodia"})
        except Exception as e:
            print(f"Warning: CCC Cambodia fetch failed ({url}): {e}")
    return items

def fetch_jobnet_listings():
    """
    Fetches corporate IT, software developer, and tech engineering listings from JobNet Cambodia.
    """
    if requests is None:
        return []
    items = []
    urls = [
        "https://www.jobnet.com.kh/jobs-in-information-technology",
        "https://www.jobnet.com.kh/jobs?category=information-technology"
    ]
    for url in urls:
        try:
            resp = requests.get(url, headers=HEADERS, timeout=15)
            if resp.status_code == 200:
                matches = re.findall(
                    r'<a[^>]+href=[\"\'](/job/[^\"\']+)[\"\'][^>]*>(.*?)</a>',
                    resp.text,
                    re.DOTALL
                )
                for href, html in matches:
                    clean = re.sub(r'<[^>]+>', '', html).strip()
                    lines = [l.strip() for l in clean.splitlines() if l.strip()]
                    if lines:
                        title = lines[0]
                        if len(title) > 3 and title.lower() not in ['view', 'apply', 'more'] and not title.startswith('('):
                            full_url = f"https://www.jobnet.com.kh{href}"
                            if not any(it["url"] == full_url for it in items):
                                items.append({"title": title, "url": full_url, "source": "JobNet"})
        except Exception as e:
            print(f"Warning: JobNet Cambodia fetch failed ({url}): {e}")
    return items

def fetch_undp_listings():
    """
    Fetches UNDP procurement notices (RFPs, RFQs, ITBs, consultancies) for Cambodia.
    The public notice board is server-rendered HTML listing every UNDP office; rows are
    filtered down to those whose 'UNDP Office/Country' mentions Cambodia.
    """
    if requests is None or BeautifulSoup is None:
        return []
    items = []
    base = "https://procurement-notices.undp.org/"
    try:
        resp = requests.get(base, headers=HEADERS, timeout=30)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "lxml")
            for row in soup.select("a.vacanciesTableLink"):
                href = row.get("href")
                spans = row.find_all("span")
                if not href or len(spans) < 3:
                    continue
                title = spans[0].get_text(strip=True)
                office = spans[2].get_text(" ", strip=True)
                if title and "cambodia" in office.lower():
                    items.append({"title": title, "url": base + href, "source": "UNDP"})
    except Exception as e:
        print(f"Warning: UNDP procurement fetch failed: {e}")
    return items

UNGM_CAMBODIA_COUNTRY_ID = 2326

def fetch_ungm_listings(pages=3):
    """
    Fetches active UN Global Marketplace (UNGM) procurement notices tagged for Cambodia.
    UNGM serves its notice table through an anti-forgery protected POST endpoint, so a
    session is opened first to obtain the verification token. The endpoint caps pages at 15 rows.
    """
    if requests is None or BeautifulSoup is None:
        return []
    items = []
    page_url = "https://www.ungm.org/Public/Notice"
    try:
        session = requests.Session()
        session.headers.update(HEADERS)
        page = session.get(page_url, timeout=30)
        soup = BeautifulSoup(page.text, "lxml")
        token_el = soup.find("input", {"name": "__RequestVerificationToken"})
        if token_el is None:
            return []

        # Resolve Cambodia's country id from the live filter list, falling back to the known id
        country_id = UNGM_CAMBODIA_COUNTRY_ID
        for opt in soup.find_all("option"):
            if opt.get_text(strip=True) == "Cambodia" and opt.get("value", "").isdigit():
                country_id = int(opt["value"])
                break

        headers = {
            "Content-Type": "application/json",
            "X-Requested-With": "XMLHttpRequest",
            "RequestVerificationToken": token_el.get("value", ""),
            "Referer": page_url,
        }
        for page_index in range(pages):
            payload = {
                "PageIndex": page_index, "PageSize": 15,
                "Title": "", "Description": "", "Reference": "",
                "PublishedFrom": "", "PublishedTo": "", "DeadlineFrom": "", "DeadlineTo": "",
                "Countries": [country_id], "Agencies": [], "UNSPSCs": [], "NoticeTypes": [],
                "SortField": "DatePublished", "SortAscending": False,
                "isPicker": False, "IsSustainable": False, "IsActive": True,
                "NoticeDisplayType": None, "NoticeSearchTotalLabelId": "noticeSearchTotal",
                "TypeOfCompetitions": [],
            }
            resp = session.post(
                "https://www.ungm.org/Public/Notice/Search", json=payload, headers=headers, timeout=30
            )
            if resp.status_code != 200:
                break
            rows = BeautifulSoup(resp.text, "lxml").select("div.dataRow")
            if not rows:
                break
            for row in rows:
                title_el = row.select_one(".ungm-title")
                link_el = row.select_one('a[href^="/Public/Notice/"]')
                if title_el is None or link_el is None:
                    continue
                title = title_el.get_text(strip=True)
                full_url = f"https://www.ungm.org{link_el['href']}"
                if title and not any(it["url"] == full_url for it in items):
                    items.append({"title": title, "url": full_url, "source": "UNGM"})
            if len(rows) < 15:
                break
    except Exception as e:
        print(f"Warning: UNGM fetch failed: {e}")
    return items

def fetch_worldbank_listings(rows=100):
    """
    Fetches World Bank-financed procurement notices for Cambodia (consultant EOIs, RFBs, RFQs)
    from the public procurement API. Contract Award notices are skipped since they are
    no longer open opportunities.
    """
    if requests is None:
        return []
    items = []
    try:
        resp = requests.get(
            "https://search.worldbank.org/api/v2/procnotices",
            params={
                "format": "json",
                "project_ctry_name_exact": "Cambodia",
                "rows": rows,
                "srt": "noticedate",
                "order": "desc",
                "fl": "id,notice_type,bid_description,project_name,notice_status",
            },
            headers=HEADERS,
            timeout=30,
        )
        if resp.status_code == 200:
            for n in resp.json().get("procnotices", []):
                if (n.get("notice_type") or "").strip().lower() == "contract award":
                    continue
                notice_id = n.get("id")
                title = (n.get("bid_description") or n.get("project_name") or "").strip()
                if notice_id and title:
                    items.append({
                        "title": title,
                        "url": f"https://projects.worldbank.org/en/projects-operations/procurement-detail/{notice_id}",
                        "source": "World Bank",
                    })
    except Exception as e:
        print(f"Warning: World Bank procurement fetch failed: {e}")
    return items

import argparse

def get_matched_keywords(title, keywords=None):
    """
    Evaluates whether a listing belongs to:
    1. IT field (Officer, Specialist, Engineer, Developer, Support, Admin)
    2. Freelancer of project website / web projects
    3. ICT / ITC / Digital consultant
    4. IT Equipment / Technology Bids and RFPs

    Avoids false positives for generic non-tech bids and non-tech consultants.
    """
    title_lower = title.lower()

    # 1. Reject listings containing explicit non-IT exclusions
    if any(ex in title_lower for ex in NON_IT_EXCLUSIONS):
        return []

    matched = []

    # 2. Direct IT roles / software / web / freelance keywords
    for kw in IT_DIRECT_KEYWORDS:
        if kw in title_lower:
            matched.append(kw)

    # 3. Short IT acronyms with strict word boundaries
    for acr in IT_SHORT_ACRONYMS:
        if re.search(rf"\b{re.escape(acr)}\b", title_lower):
            matched.append(acr)

    # 4. IT / ICT / ITC / Website Consultant
    if any(ck in title_lower for ck in CONSULTANT_KEYWORDS):
        for tc in TECH_CONTEXT:
            if len(tc) <= 3:
                if re.search(rf"\b{re.escape(tc)}\b", title_lower):
                    matched.append(f"consultant ({tc})")
            else:
                if tc in title_lower:
                    matched.append(f"consultant ({tc})")
        for acr in ["it", "ict", "itc"]:
            if re.search(rf"\b{re.escape(acr)}\b", title_lower) and f"consultant ({acr})" not in matched:
                matched.append(f"consultant ({acr})")

    # 5. IT Bids / RFPs / Procurement
    if any(bk in title_lower for bk in BID_KEYWORDS):
        for tc in ["it equipment", "computer", "laptop", "tablet", "server", "software", "website", "network", "digital"]:
            if tc in title_lower:
                matched.append(f"bid ({tc})")
        if re.search(r"\bit\b", title_lower) and "bid (it)" not in matched:
            matched.append("bid (it)")

    return list(dict.fromkeys(matched))

def is_matching_keyword(title, keywords=None):
    """
    Checks if a job title matches IT, freelance website, or ICT/ITC consultant criteria.
    """
    return len(get_matched_keywords(title, keywords)) > 0

def filter_new_matches(listings, conn, dry_run=False):
    new_matches = []
    cursor = conn.cursor()

    for job in listings:
        if is_matching_keyword(job["title"]):
            cursor.execute("SELECT 1 FROM seen_jobs WHERE url = ?", (job["url"],))
            if not cursor.fetchone():
                if not dry_run:
                    cursor.execute("INSERT INTO seen_jobs VALUES (?)", (job["url"],))
                job_copy = dict(job)
                job_copy["matched_keywords"] = get_matched_keywords(job["title"])
                new_matches.append(job_copy)

    if not dry_run:
        conn.commit()
    return new_matches

def print_terminal_results(jobs, title="MATCHING OPPORTUNITIES", empty_message=None):
    separator = "=" * 80
    sub_sep = "-" * 80

    print(f"\n{separator}")
    print(f"📋 {title} ({len(jobs)})")
    print(f"{sub_sep}")

    if not jobs:
        if empty_message:
            print(f"  {empty_message}")
        else:
            print("  No listings to display.")
    else:
        for idx, job in enumerate(jobs, start=1):
            title_text = job.get("title", "Untitled")
            url = job.get("url", "No URL")
            keywords = job.get("matched_keywords") or get_matched_keywords(title_text)
            kw_str = ", ".join(keywords) if keywords else "n/a"
            status_tag = f" [{job['status']}]" if "status" in job else ""

            source = job.get("source", "BongThom")
            print(f" [{idx:02d}] {title_text}{status_tag}")
            print(f"      🌐 Portal:   {source}")
            print(f"      🏷️  Keywords: {kw_str}")
            print(f"      🔗 Link:     {url}")
            if idx < len(jobs):
                print()

    print(f"{separator}\n")

def save_matches_to_file(jobs, filepath="matches.txt", title="MATCHING OPPORTUNITIES"):
    """
    Saves the matched projects to a formatted text file.
    """
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    separator = "=" * 80
    sub_sep = "-" * 80

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(f"{separator}\n")
        f.write("CAMBODIA IT CONSULTANT RADAR\n")
        f.write(f"Report: {title}\n")
        f.write(f"Generated at: {timestamp}\n")
        f.write(f"Total Matches: {len(jobs)}\n")
        f.write(f"Portals: BongThom, ReliefWeb Cambodia, CCC Cambodia, JobNet Cambodia, UNDP, UNGM, World Bank\n")
        f.write(f"Filter Focus: IT Field, Freelance Web Projects, ICT/ITC Consultants\n")
        f.write(f"{separator}\n\n")

        if not jobs:
            f.write("No matching opportunities found.\n")
        else:
            for idx, job in enumerate(jobs, start=1):
                title_text = job.get("title", "Untitled")
                url = job.get("url", "No URL")
                source = job.get("source", "BongThom")
                keywords = job.get("matched_keywords") or get_matched_keywords(title_text)
                kw_str = ", ".join(keywords) if keywords else "n/a"
                status_tag = f" [{job['status']}]" if "status" in job else ""

                f.write(f"[{idx:02d}] {title_text}{status_tag}\n")
                f.write(f"     Portal:   {source}\n")
                f.write(f"     Keywords: {kw_str}\n")
                f.write(f"     Link:     {url}\n\n")

        f.write(f"{sub_sep}\n")
        f.write(f"End of Report ({len(jobs)} items)\n")
        f.write(f"{separator}\n")

    print(f"📄 Created text file of matched results: '{filepath}' ({len(jobs)} match(es))\n")

def send_telegram(bot_token, chat_id, jobs):
    if not jobs or not bot_token or not chat_id:
        print(f"Found {len(jobs)} matches. Telegram alert skipped (missing token/chat_id or empty list).")
        return

    if requests is None:
        raise ImportError("The 'requests' package is required to send Telegram alerts.")

    # Chunk messages if list is long to stay well under Telegram's 4096 character limit
    MAX_MESSAGE_LENGTH = 3800
    header = f"🔔 *Cambodia IT Consultant Radar ({len(jobs)} new)*\n\n"
    current_body = header
    messages = []

    for j in jobs:
        source = j.get("source", "BongThom")
        clean_title = (
            j["title"]
            .replace("[", "\\[")
            .replace("]", "\\]")
            .replace("*", "\\*")
            .replace("_", "\\_")
        )
        line = f"• *[{source}]* [{clean_title}]({j['url']})\n"

        if len(current_body) + len(line) > MAX_MESSAGE_LENGTH:
            messages.append(current_body.strip())
            current_body = f"🔔 *Cambodia IT Consultant Radar (Continued)*\n\n{line}"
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
    Collects opportunity and project listings from multiple Cambodian portals:
    - BongThom (General, NGO, and corporate listings)
    - ReliefWeb Cambodia (UN & international NGO consultancies and tenders)
    - CCC Cambodia (Civil society, NGO announcements, and RFPs)
    - JobNet Cambodia (Corporate IT and software development positions)
    - UNDP Procurement Notices (RFPs/RFQs/consultancies for Cambodia)
    - UNGM (UN Global Marketplace notices tagged for Cambodia)
    - World Bank (Bank-financed tenders and consultant EOIs for Cambodia)
    """
    all_listings = []

    print("  [1/7] Fetching BongThom listings...")
    bongthom_items = fetch_bongthom_listings()
    for it in bongthom_items:
        it.setdefault("source", "BongThom")
    all_listings.extend(bongthom_items)
    print(f"        ✓ {len(bongthom_items)} listings from BongThom")

    print("  [2/7] Fetching ReliefWeb Cambodia consultancies & tenders...")
    rw_items = fetch_reliefweb_listings()
    for it in rw_items:
        it.setdefault("source", "ReliefWeb")
    all_listings.extend(rw_items)
    print(f"        ✓ {len(rw_items)} listings from ReliefWeb")

    print("  [3/7] Fetching CCC Cambodia announcements & RFPs...")
    ccc_items = fetch_ccc_listings()
    for it in ccc_items:
        it.setdefault("source", "CCC Cambodia")
    all_listings.extend(ccc_items)
    print(f"        ✓ {len(ccc_items)} listings from CCC Cambodia")

    print("  [4/7] Fetching JobNet Cambodia IT & engineering listings...")
    jobnet_items = fetch_jobnet_listings()
    for it in jobnet_items:
        it.setdefault("source", "JobNet")
    all_listings.extend(jobnet_items)
    print(f"        ✓ {len(jobnet_items)} listings from JobNet Cambodia")

    print("  [5/7] Fetching UNDP procurement notices...")
    undp_items = fetch_undp_listings()
    for it in undp_items:
        it.setdefault("source", "UNDP")
    all_listings.extend(undp_items)
    print(f"        ✓ {len(undp_items)} listings from UNDP")

    print("  [6/7] Fetching UNGM (UN Global Marketplace) notices...")
    ungm_items = fetch_ungm_listings()
    for it in ungm_items:
        it.setdefault("source", "UNGM")
    all_listings.extend(ungm_items)
    print(f"        ✓ {len(ungm_items)} listings from UNGM")

    print("  [7/7] Fetching World Bank procurement notices...")
    wb_items = fetch_worldbank_listings()
    for it in wb_items:
        it.setdefault("source", "World Bank")
    all_listings.extend(wb_items)
    print(f"        ✓ {len(wb_items)} listings from World Bank")

    return all_listings

def main():
    parser = argparse.ArgumentParser(
        description="Cambodia Project & Requirement Scraper - Monitor procurement, bids, and consultancies."
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Display all active matching opportunities in terminal (including previously seen)."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview results in terminal without saving to jobs.db or sending Telegram alerts."
    )
    parser.add_argument(
        "--output",
        "-o",
        type=str,
        default="matches.txt",
        help="Path of text file to save matching results (default: matches.txt)."
    )
    parser.add_argument(
        "--no-file",
        action="store_true",
        help="Skip creating the result text file."
    )
    args = parser.parse_args()

    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")

    print("\n" + "=" * 80)
    print("🇰🇭  CAMBODIA IT CONSULTANT RADAR")
    print("=" * 80)
    print("🌐 Fetching listings from Cambodian portals...")

    conn = init_db()
    listings = fetch_all_listings()
    print(f"✓ Total listings scanned: {len(listings)}")
    print(f"✓ Active keyword filters: {', '.join(KEYWORDS)}")

    cursor = conn.cursor()

    if args.all:
        # Show all matches currently active, marking whether they are NEW or previously SEEN
        all_matches = []
        for job in listings:
            if is_matching_keyword(job["title"]):
                cursor.execute("SELECT 1 FROM seen_jobs WHERE url = ?", (job["url"],))
                is_seen = cursor.fetchone() is not None
                job_entry = dict(job)
                job_entry["matched_keywords"] = get_matched_keywords(job["title"])
                job_entry["status"] = "SEEN" if is_seen else "NEW ✨"
                all_matches.append(job_entry)

        print_terminal_results(
            all_matches,
            title="ALL ACTIVE MATCHING OPPORTUNITIES",
            empty_message="No opportunities matched current keyword criteria."
        )

        if not args.no_file and all_matches:
            save_matches_to_file(
                all_matches,
                filepath=args.output,
                title="ALL ACTIVE MATCHING OPPORTUNITIES"
            )

        if not args.dry_run:
            new_jobs = [j for j in all_matches if "NEW" in j.get("status", "")]
            if new_jobs:
                for j in new_jobs:
                    cursor.execute("INSERT OR IGNORE INTO seen_jobs VALUES (?)", (j["url"],))
                conn.commit()
                send_telegram(token, chat_id, new_jobs)
            else:
                if not token or not chat_id:
                    print("ℹ️  Telegram alerts: Skipped (missing TELEGRAM_BOT_TOKEN/CHAT_ID or 0 new jobs).")
    else:
        new_jobs = filter_new_matches(listings, conn, dry_run=args.dry_run)

        empty_msg = (
            "No new matching listings since last run.\n"
            "  ℹ️  Seen URLs are recorded in 'jobs.db' to avoid duplicate alerts.\n"
            "  💡 Tip: Run with `python scraper.py --all` to view all active matches,\n"
            "          or delete 'jobs.db' (`rm jobs.db`) to reset history."
        )

        header_title = "NEW MATCHING OPPORTUNITIES"
        if args.dry_run:
            header_title += " [DRY RUN - DB NOT MODIFIED]"

        print_terminal_results(
            new_jobs,
            title=header_title,
            empty_message=empty_msg
        )

        if not args.no_file and new_jobs:
            save_matches_to_file(
                new_jobs,
                filepath=args.output,
                title=header_title
            )

        if not args.dry_run:
            send_telegram(token, chat_id, new_jobs)
        else:
            print("ℹ️  [Dry Run Mode] Telegram alerts and jobs.db updates skipped.")

    conn.close()

if __name__ == "__main__":
    main()

