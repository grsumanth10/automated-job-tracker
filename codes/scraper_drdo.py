import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
import re
import urllib3

# Suppress insecure request warnings if fallback is triggered
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Direct recruitment landing page often responds faster than bare domain
DRDO_URLS = [
    "https://rac.gov.in/index.php",
    "https://rac.gov.in",
    "https://www.drdo.gov.in/careers"
]

BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
}

def fetch_drdo_notifications():
    session = requests.Session()
    session.headers.update(BROWSER_HEADERS)
    
    html_content = None
    successful_url = None

    for target_url in DRDO_URLS:
        print(f"Connecting to: {target_url}...")
        try:
            # NIC servers are often slow; set a 25s timeout and allow redirects
            response = session.get(target_url, timeout=25, verify=False, allow_redirects=True)
            if response.status_code == 200:
                html_content = response.text
                successful_url = target_url
                print(f"Connected successfully to {target_url}")
                break
        except Exception as err:
            print(f"  Attempt failed for {target_url}: {err}")

    if not html_content:
        print("Error: Could not reach DRDO portals through standard endpoints.")
        return []

    soup = BeautifulSoup(html_content, "html.parser")
    notifications = []
    seen_urls = set()

    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"].strip()
        raw_text = re.sub(r"\s+", " ", a_tag.get_text()).strip()
        full_url = urljoin(successful_url, href)

        if full_url in seen_urls or href.startswith("#") or not href:
            continue

        lower_text = raw_text.lower()
        lower_href = href.lower()

        is_relevant = any(kw in lower_text or kw in lower_href for kw in [
            "advt", "recruitment", "scientist", "fellowship", "jrf", ".pdf", "view"
        ])

        if is_relevant and len(raw_text) > 3:
            if ".pdf" in lower_href or "download" in lower_href or "advt" in lower_href:
                notifications.append((raw_text, full_url))
                seen_urls.add(full_url)

    print(f"Found {len(notifications)} candidate notification link(s).")
    return notifications

if __name__ == "__main__":
    items = fetch_drdo_notifications()
    for idx, (title, link) in enumerate(items[:5], 1):
        print(f"[{idx}] {title}")
        print(f"     URL: {link}\n")