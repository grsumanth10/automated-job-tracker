import os
import re
import sqlite3
import requests
import urllib3
from datetime import datetime
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from io import BytesIO
from pypdf import PdfReader

from email_notifier import send_email_alert

# Suppress insecure SSL warnings for government portal certificates
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

DB_FILE = "jobs_tracker.db"
ISRO_BASE_URL = "https://www.isro.gov.in/Careers.html"
BEL_PORTAL_URL = "https://bel-india.in/job-notifications/"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}

BRANCH_PATTERNS = {
    "Electronics / ECE": r"\b(electronics|ece|telecommunication)\b",
    "Mechanical": r"\b(mechanical|mech)\b",
}

ROLE_PATTERNS = {
    "Scientist / Engineer 'SC'": r"\bscientist\s*/?\s*engineer\s*[-']?\s*sc\b",
    "Probationary Engineer": r"\bprobationary\s+engineer\b",
    "Graduate Apprentice": r"\bgraduate\s+apprentice\b",
    "Technical Assistant": r"\btechnical\s+assistant\b",
    "Fresher Entry": r"\b(fresher[s]?|no\s+experience)\b",
    "Engineer (General)": r"\bengineer[s]?\b",
}

# Applied strictly to the circular title / URL (avoids false-positive rejection from boilerplate text)
TITLE_EXCLUDE_PATTERNS = [
    r"\bdirector\b",
    r"\bgeneral\s+manager\b",
    r"\bmanaging\s+director\b",
    r"\badvisor\b",
    r"\bapplication[-_ ]form\b",
    r"\bproforma\b",
    r"\bbiodata\b",
]

# Applied across the entire document text
CONTENT_EXCLUDE_PATTERNS = [
    r"\badmit\s*card\b",
    r"\banswer\s*key\b",
    r"\bscreened[- ]in\b",
    r"\bschedule\s*of\s*interview\b",
    r"\binterview\s*results?\b",
    r"\bcbt\s*held\s*on\b",
    r"\bmedical\s+officer\b",
    r"\baccounts\s+officer\b",
    r"\bdeputation\b",
    r"\bdriver\b",
]

MONTH_MAP = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "september": 9, "oct": 10, "october": 10,
    "nov": 11, "november": 11, "dec": 12, "december": 12
}

# --- Database Storage Layer ---
def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS seen_jobs (
            id TEXT PRIMARY KEY,
            title TEXT,
            source TEXT,
            found_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

def is_already_seen(job_id: str) -> bool:
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM seen_jobs WHERE id = ?", (job_id,))
    exists = cursor.fetchone() is not None
    conn.close()
    return exists

def record_job(job_id: str, title: str, source: str):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("INSERT OR IGNORE INTO seen_jobs (id, title, source) VALUES (?, ?, ?)", (job_id, title, source))
    conn.commit()
    conn.close()

# --- Deadline Parsing & Validation ---
def parse_detected_date(date_str: str):
    date_str = date_str.strip().lower()

    num_match = re.search(r"(\d{1,2})[./-](\d{1,2})[./-](\d{4})", date_str)
    if num_match:
        d, m, y = map(int, num_match.groups())
        try:
            return datetime(y, m, d).date()
        except ValueError:
            pass

    word_match = re.search(r"(\d{1,2})(?:st|nd|rd|th)?[\s\-_]+([a-z]+)[\s\-_]+(\d{4})", date_str)
    if word_match:
        d_str, month_str, y_str = word_match.groups()
        if month_str in MONTH_MAP:
            try:
                return datetime(int(y_str), MONTH_MAP[month_str], int(d_str)).date()
            except ValueError:
                pass
    return None

def is_deadline_passed(text: str) -> bool:
    """
    Evaluates whether the application closing date or walk-in drive date has passed.
    Handles table extractions where dates and headings land on separate lines.
    """
    detected_closing_dates = []

    # 1. Direct regex for explicit headers across multi-line gaps
    header_patterns = [
        r"(?:last\s+date|closing\s+date|submission\s+of\s+online\s+application|apply\s+online\s+by)\b.{0,300}?(\b\d{1,2}[./-]\d{1,2}[./-]\d{4}\b)",
        r"(?:walk\s*[-–]?\s*in(?:\s+interview)?|drive\s+schedule)\b.{0,150}?(\b\d{1,2}[./-]\d{1,2}[./-]\d{4}\b)",
        r"(\b\d{1,2}[./-]\d{1,2}[./-]\d{4}\b)\s*\(\s*\d{4}\s*hrs\s*\)",  # Walk-in timestamp: e.g. "22.10.2026 (1000 Hrs)"
        r"(?:last\s+date|closing\s+date|submission)\b.{0,100}?(\b\d{1,2}(?:st|nd|rd|th)?\s+[a-zA-Z]+\s+\d{4}\b)"
    ]

    for pat in header_patterns:
        for match in re.finditer(pat, text, re.IGNORECASE | re.DOTALL):
            parsed = parse_detected_date(match.group(1))
            if parsed:
                detected_closing_dates.append(parsed)

    # 2. Lookahead scanner for table extractions where labels and dates sit on separate lines
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for idx, line in enumerate(lines):
        if any(term in line.lower() for term in ["last date", "closing date", "walk–in", "walk-in", "submission"]):
            for lookahead in lines[idx : idx + 8]:
                m = re.search(r"\b(\d{1,2}[./-]\d{1,2}[./-]\d{4})\b", lookahead)
                if m:
                    parsed = parse_detected_date(m.group(1))
                    if parsed:
                        detected_closing_dates.append(parsed)

    # 3. Fallback: interval phrases
    if not detected_closing_dates:
        fallback_patterns = [
            r"(?:portal\s+will\s+be\s+available|open\s+from).{0,60}?\bto\b.{0,40}?(\b\d{1,2}[./-]\d{1,2}[./-]\d{4}\b)"
        ]
        for pat in fallback_patterns:
            for match in re.finditer(pat, text, re.IGNORECASE | re.DOTALL):
                parsed = parse_detected_date(match.group(1))
                if parsed:
                    detected_closing_dates.append(parsed)

    if detected_closing_dates:
        final_deadline = max(detected_closing_dates)
        if final_deadline < datetime.now().date():
            return True   # Expired
        return False      # Active

    return False

# --- Eligibility & Relevance Engine ---
def matches_criteria(title: str, text: str):
    title_lower = title.lower()
    text_lower = text.lower()

    # Reject executive posts or blank forms based on title/filename
    for exc in TITLE_EXCLUDE_PATTERNS:
        if re.search(exc, title_lower):
            return None

    # Reject examination result notices or admin circulars
    for exc in CONTENT_EXCLUDE_PATTERNS:
        if re.search(exc, text_lower):
            return None

    if is_deadline_passed(text):
        return None

    # Sanitize corporate letterheads so PSU names don't trigger the ECE branch falsely
    sanitized_text = re.sub(r"\bbharat\s+electronics(?:\s+limited)?\b", "", text_lower)

    matched_branches = [label for label, pattern in BRANCH_PATTERNS.items() if re.search(pattern, sanitized_text)]
    matched_roles = [label for label, pattern in ROLE_PATTERNS.items() if re.search(pattern, sanitized_text)]

    # Strictly require BOTH an engineering branch AND a recognized entry/engineering role
    if matched_branches and matched_roles:
        return {"branches": matched_branches, "roles": matched_roles}
    return None

# --- PDF Extractor ---
def extract_pdf_snippet(pdf_url: str, max_pages: int = 25) -> str:
    try:
        res = requests.get(pdf_url, headers=HEADERS, timeout=20, verify=False)
        res.raise_for_status()
        reader = PdfReader(BytesIO(res.content))

        text = ""
        for page in reader.pages[:max_pages]:
            text += (page.extract_text() or "") + "\n"
        return text
    except Exception:
        return ""

def find_pdf_in_landing_page(landing_url: str) -> str:
    try:
        res = requests.get(landing_url, headers=HEADERS, timeout=15)
        soup = BeautifulSoup(res.text, "html.parser")
        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"].strip()
            if ".pdf" in href.lower():
                return urljoin(landing_url, href)
    except Exception:
        pass
    return ""

# --- Scrapers ---
def process_isro_portal():
    print("\n--- Checking ISRO Portal ---")
    try:
        res = requests.get(ISRO_BASE_URL, headers=HEADERS, timeout=15)
        res.raise_for_status()
    except Exception as e:
        print(f"Failed to access ISRO: {e}")
        return 0

    soup = BeautifulSoup(res.text, "html.parser")
    found_count = 0

    for link in soup.find_all("a", href=True):
        raw_text = re.sub(r"\s+", " ", link.get_text()).strip()
        full_url = urljoin(ISRO_BASE_URL, link["href"].strip())

        if any(term in raw_text.lower() for term in ["advt", "recruitment", "inviting online"]):
            if any(re.search(exc, raw_text.lower()) for exc in TITLE_EXCLUDE_PATTERNS):
                continue

            pdf_url = find_pdf_in_landing_page(full_url)
            if not pdf_url or is_already_seen(pdf_url):
                continue

            pdf_text = extract_pdf_snippet(pdf_url)
            searchable_content = f"{raw_text}\n{pdf_text}"

            result = matches_criteria(raw_text, searchable_content)
            if result:
                found_count += 1
                print(f"🚨 Match [ISRO]: {raw_text[:70]}...")
                email_sent = send_email_alert(raw_text, "ISRO", pdf_url, result["branches"], result["roles"])
                if email_sent:
                    record_job(pdf_url, raw_text, "ISRO")
                    print("✓ Alert sent.")
            else:
                record_job(pdf_url, raw_text, "ISRO")

    return found_count

def process_bel_portal():
    print("\n--- Checking Bharat Electronics Limited (BEL) ---")
    try:
        res = requests.get(BEL_PORTAL_URL, headers=HEADERS, timeout=25, verify=False)
        res.raise_for_status()
    except Exception as e:
        print(f"Failed to access BEL: {e}")
        return 0

    soup = BeautifulSoup(res.text, "html.parser")
    found_count = 0

    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"].strip()
        link_text = re.sub(r"\s+", " ", a_tag.get_text()).strip()
        full_url = urljoin(BEL_PORTAL_URL, href)

        if not href.lower().endswith(".pdf") or is_already_seen(full_url):
            continue

        parent = a_tag.find_parent(["li", "tr", "div"])
        container_text = re.sub(r"\s+", " ", parent.get_text()).strip() if parent else link_text
        clean_title = container_text.split("Prescribed Format")[0].split("Click here")[0].strip()
        if len(clean_title) < 10:
            clean_title = f"BEL Circular: {os.path.basename(href)}"

        # Fast skip based on URL filename or heading text
        if any(re.search(exc, full_url.lower()) or re.search(exc, clean_title.lower()) for exc in TITLE_EXCLUDE_PATTERNS):
            record_job(full_url, clean_title, "BEL")
            continue

        if any(term in container_text.lower() for term in ["recruitment", "engineer", "officer", "apprentice", "adv"]):
            pdf_text = extract_pdf_snippet(full_url)
            searchable_content = f"{clean_title}\n{pdf_text}"

            result = matches_criteria(clean_title, searchable_content)
            if result:
                found_count += 1
                print(f"\n🚨 Match [BEL]: {clean_title[:70]}...")
                print(f"Roles: {result['roles']} | Disciplines: {result['branches']}")
                email_sent = send_email_alert(clean_title, "BEL", full_url, result["branches"], result["roles"])
                if email_sent:
                    record_job(full_url, clean_title, "BEL")
                    print("✓ Alert sent.")
            else:
                record_job(full_url, clean_title, "BEL")

    return found_count

def run_all_trackers():
    init_db()
    isro_count = process_isro_portal()
    bel_count = process_bel_portal()

    total = isro_count + bel_count
    if total == 0:
        print("\nAll circulars are up to date. No new active openings.")
    else:
        print(f"\nCompleted run: {total} active circular(s) alerted.")

if __name__ == "__main__":
    run_all_trackers()