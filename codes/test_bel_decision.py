import os
import requests
import urllib3
from io import BytesIO
from pypdf import PdfReader
from tracker import matches_criteria, is_deadline_passed, extract_pdf_snippet, is_already_seen, DB_FILE

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

URL = "https://bel-india.in/wp-content/uploads/2026/10/External-Ad-2026-English-1.pdf"
title = "BEL Circular: External-Ad-2026-English-1.pdf"

print(f"Checking DB File: {DB_FILE} (Exists: {os.path.exists(DB_FILE)})")
if os.path.exists(DB_FILE):
    print(f"Is URL in DB already? -> {is_already_seen(URL)}")

print("\nExtracting PDF text...")
pdf_text = extract_pdf_snippet(URL)
searchable_content = f"{title}\n{pdf_text}"

print(f"Extracted Length: {len(pdf_text)} characters")
deadline_passed = is_deadline_passed(searchable_content)
print(f"is_deadline_passed() -> {deadline_passed}")

match_result = matches_criteria(searchable_content)
print(f"matches_criteria() -> {match_result}")