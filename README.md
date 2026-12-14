# Automated PSU Recruitment Scraper & Persistent Job Tracker

Automated Python utility that monitors public sector portals (ISRO, BEL, BHEL, DRDO) for Electronics and Mechanical Engineering openings, extracts eligibility criteria from multi-page PDF circulars using `pypdf`, and stores deduplicated listings in a normalized SQLite database (`jobs_tracker.db`).

## Tech Stack
- **Language:** Python 3
- **Scraping & PDF Parsing:** `requests`, `BeautifulSoup4`, `pypdf`
- **Database:** SQLite (`UNIQUE` URL constraints, deadline filtering)
- **Notifications:** SMTP (`smtplib` with Gmail App Password via environment variables)