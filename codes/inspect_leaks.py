import requests
import urllib3
import re
from io import BytesIO
from pypdf import PdfReader

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

urls = [
    ("NWCS", "https://bel-india.in/wp-content/uploads/2026/10/PE-Advt-NWCS-Final.pdf"),
    ("Apprentice", "https://bel-india.in/wp-content/uploads/2026/10/Advertisement_App_final.pdf")
]

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
}

for label, url in urls:
    print(f"\n================ {label} ================")
    res = requests.get(url, headers=headers, verify=False, timeout=20)
    reader = PdfReader(BytesIO(res.content))
    full_text = "\n".join([page.extract_text() or "" for page in reader.pages[:10]])
    
    # Find all DD.MM.YYYY dates in document
    dates_found = re.findall(r"\b\d{1,2}[./-]\d{1,2}[./-]\d{4}\b", full_text)
    print(f"All dates extracted: {set(dates_found)}")
    
    # Print lines that contain dates
    print("\nLines with dates:")
    for line in full_text.splitlines():
        if re.search(r"\b\d{1,2}[./-]\d{1,2}[./-]\d{4}\b", line):
            print("  ->", line.strip())