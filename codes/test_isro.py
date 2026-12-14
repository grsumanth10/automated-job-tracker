import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from io import BytesIO
import re
from pypdf import PdfReader

BASE_URL = "https://www.isro.gov.in/Careers.html"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}

# Regex criteria
BRANCH_PATTERNS = [
    r"\belectronics\b",
    r"\bece\b",
    r"\belectronics\s*(?:&|and)\s*communication\b",
    r"\bmechanical\b",
    r"\bmech\b",
]

ROLE_PATTERNS = [
    r"\bscientist\s*/?\s*engineer\s*[-']?\s*sc\b",
    r"\bgraduate\s+apprentice\b",
    r"\btechnical\s+assistant\b",
    r"\bfresher[s]?\b",
]

EXCLUDE_PATTERNS = [
    r"\bmedical\s+officer\b",
    r"\baccounts\s+officer\b",
    r"\bdeputation\b",
    r"\bdriver\b",
]

def matches_criteria(text: str):
    """Returns matched tags if the text meets eligibility, otherwise empty list."""
    text_lower = text.lower()

    # 1. Check for disqualifying terms
    for exc in EXCLUDE_PATTERNS:
        if re.search(exc, text_lower):
            return None  # Disqualified

    matched_branches = [p for p in BRANCH_PATTERNS if re.search(p, text_lower)]
    matched_roles = [p for p in ROLE_PATTERNS if re.search(p, text_lower)]

    # We want either a matching branch or an entry-level technical role
    if matched_branches or matched_roles:
        return {
            "branches": [b.strip(r"\b") for b in matched_branches],
            "roles": [r.strip(r"\b") for r in matched_roles],
        }
    return None

def extract_pdf_snippet(pdf_url: str, max_pages: int = 2) -> str:
    try:
        res = requests.get(pdf_url, headers=HEADERS, timeout=15)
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

def scan_all_isro_notifications():
    print(f"Connecting to {BASE_URL}...")
    res = requests.get(BASE_URL, headers=HEADERS, timeout=15)
    soup = BeautifulSoup(res.text, "html.parser")

    print("Analyzing all active circulars against criteria...\n" + "=" * 60)

    for link in soup.find_all("a", href=True):
        raw_text = re.sub(r"\s+", " ", link.get_text()).strip()
        full_url = urljoin(BASE_URL, link["href"].strip())

        if any(term in raw_text.lower() for term in ["advt", "recruitment", "inviting online"]):
            if any(skip in raw_text.lower() for skip in ["answer key", "response sheet", "director"]):
                continue

            pdf_url = find_pdf_in_landing_page(full_url)
            if not pdf_url:
                continue

            pdf_text = extract_pdf_snippet(pdf_url, max_pages=2)
            # Combine title + PDF content for searching
            searchable_content = f"{raw_text}\n{pdf_text}"

            result = matches_criteria(searchable_content)
            if result:
                print(f"MATCH FOUND: {raw_text}")
                print(f"Branches: {result['branches']}")
                print(f"Roles: {result['roles']}")
                print(f"PDF Link: {pdf_url}")
                print("-" * 60)
            else:
                print(f"Skipped (No Match / Disqualified): {raw_text[:60]}...")

if __name__ == "__main__":
    scan_all_isro_notifications()