import re
import requests
import urllib3
from bs4 import BeautifulSoup
from urllib.parse import urljoin

# Silence the InsecureRequestWarning triggered by verify=False
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BEL_PORTAL_URL = "https://bel-india.in/job-notifications/"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

def fetch_bel_notifications():
    """
    Scrapes https://bel-india.in/job-notifications/ with SSL verification relaxed.
    Returns a list of tuples: (title, pdf_url)
    """
    print(f"Connecting to BEL Job Notifications ({BEL_PORTAL_URL})...")
    try:
        # verify=False prevents the SSL CERTIFICATE_VERIFY_FAILED exception
        response = requests.get(BEL_PORTAL_URL, headers=HEADERS, timeout=25, verify=False)
        response.raise_for_status()
    except Exception as e:
        print(f"Failed to access BEL portal: {e}")
        return []

    soup = BeautifulSoup(response.text, "html.parser")
    notifications = []
    seen_urls = set()

    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"].strip()
        link_text = re.sub(r"\s+", " ", a_tag.get_text()).strip()
        full_url = urljoin(BEL_PORTAL_URL, href)

        if not href.lower().endswith(".pdf") or full_url in seen_urls:
            continue

        parent = a_tag.find_parent(["li", "tr", "div"])
        container_text = re.sub(r"\s+", " ", parent.get_text()).strip() if parent else link_text

        # Keep relevant recruitment circulars and skip auxiliary forms/certificates
        if any(term in container_text.lower() for term in ["recruitment", "engineer", "officer", "apprentice", "adv"]):
            if not any(doc in link_text.lower() for doc in ["format", "certificate", "instruction", "annexure", "medical"]):
                clean_title = container_text.split("Prescribed Format")[0].split("Click here")[0].strip()
                if len(clean_title) > 10:
                    notifications.append((clean_title, full_url))
                    seen_urls.add(full_url)

    print(f"Found {len(notifications)} candidate BEL notification(s).")
    return notifications

if __name__ == "__main__":
    items = fetch_bel_notifications()
    for idx, (title, link) in enumerate(items[:5], 1):
        print(f"[{idx}] {title}")
        print(f"     PDF: {link}\n")