import requests
import urllib3
import re
from io import BytesIO
from pypdf import PdfReader
from datetime import datetime

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

URL = "https://bel-india.in/wp-content/uploads/2026/10/External-Ad-2026-English-1.pdf"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
}

print("Downloading PDF...")
res = requests.get(URL, headers=HEADERS, verify=False, timeout=20)
reader = PdfReader(BytesIO(res.content))

text = ""
for page in reader.pages:
    text += (page.extract_text() or "") + "\n"

print(f"Total Pages Extracted: {len(reader.pages)}")
print(f"Total Characters: {len(text)}")

# Check Role Patterns
roles_matched = [r for r in ["scientist", "engineer", "probationary", "apprentice"] if re.search(rf"\b{r}\b", text, re.I)]
branches_matched = [b for b in ["electronics", "ece", "mechanical", "mech"] if re.search(rf"\b{b}\b", text, re.I)]

print(f"Roles matched: {roles_matched}")
print(f"Branches matched: {branches_matched}")

# Find all DD.MM.YYYY dates in document
all_dates = re.findall(r"\b\d{1,2}[./-]\d{1,2}[./-]\d{4}\b", text)
print(f"Dates found in full PDF: {set(all_dates)}")

# Check explicit match for closing deadline phrase
table_dates = re.findall(r"Last\s+Date[^\n\d]{0,80}(\d{1,2}[./-]\d{1,2}[./-]\d{4})", text, re.I)
print(f"Closing dates matched near 'Last Date': {table_dates}")