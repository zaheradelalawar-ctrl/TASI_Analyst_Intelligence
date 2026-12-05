"""
Automated Email Dispatcher for TASI Analyst Intelligence
Locates the latest generated HTML report and Excel workbook,
embeds the full HTML report in the email body, and attaches the files.
"""

import fnmatch
import os
import smtplib
import sys
from datetime import datetime
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = PROJECT_ROOT / "output"


def find_latest_file(pattern: str) -> Path | None:
    if not OUTPUT_DIR.exists():
        return None
    files = list(OUTPUT_DIR.glob(pattern))
    if not files:
        # Case-insensitive glob fallback for Linux runners
        files = [
            f for f in OUTPUT_DIR.iterdir()
            if f.is_file() and fnmatch.fnmatch(f.name.lower(), pattern.lower())
        ]
    if not files:
        return None
    # Sort by modification time descending
    files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
    return files[0]


def send_report_email():
    recipient_email = (os.getenv("RECIPIENT_EMAIL") or "").strip() or "zaheradelalawar@gmail.com"
    smtp_server = (os.getenv("SMTP_SERVER") or "").strip() or "smtp.gmail.com"
    smtp_port = int((os.getenv("SMTP_PORT") or "").strip() or "587")

    # Support both MAIL_ and SMTP_ environment variable names
    smtp_user = (os.getenv("MAIL_USERNAME") or os.getenv("SMTP_USERNAME") or "").strip()
    smtp_password = (os.getenv("MAIL_PASSWORD") or os.getenv("SMTP_PASSWORD") or "").strip()

    if not smtp_user or not smtp_password:
        print("[ERROR] Neither MAIL_USERNAME nor SMTP_USERNAME is set in GitHub Secrets / environment!")
        print("Please check your GitHub Repository Secrets.")
        sys.exit(1)

    # 1. Locate Latest HTML Report
    latest_html = find_latest_file("*Analyst_Report_*.html") or find_latest_file("*.html")
    if not latest_html or not latest_html.exists():
        print(f"[ERROR] No HTML report found in {OUTPUT_DIR}!")
        print(f"Available files: {[f.name for f in OUTPUT_DIR.glob('*')]}")
        sys.exit(1)

    print(f"Found latest HTML report: {latest_html.name} ({latest_html.stat().st_size:,} bytes)")

    # 2. Locate Latest Excel Workbook
    latest_xlsx = find_latest_file("*Analyst_Report_*.xlsx") or find_latest_file("*.xlsx")
    if latest_xlsx and latest_xlsx.exists():
        print(f"Found latest Excel report: {latest_xlsx.name} ({latest_xlsx.stat().st_size:,} bytes)")
    else:
        print(f"[WARNING] No Excel report found in {OUTPUT_DIR}")

    # Read HTML Content
    with open(latest_html, "r", encoding="utf-8") as f:
        html_content = f.read()

    if not html_content.strip():
        print(f"[ERROR] HTML report file {latest_html.name} is empty!")
        sys.exit(1)

    today_str = datetime.now().strftime("%Y-%m-%d")
    subject = f"📊 TASI Analyst Intelligence Report — {today_str}"

    # Build Email Message
    msg = MIMEMultipart("mixed")
    msg["From"] = f"TASI Analyst Intelligence <{smtp_user}>"
    msg["To"] = recipient_email
    msg["Subject"] = subject

    # Embed HTML Report directly in email body
    alt_part = MIMEMultipart("alternative")
    plain_text = f"TASI Analyst Intelligence consensus report for {today_str}.\nPlease view this email in an HTML-capable client or open the attached files."
    alt_part.attach(MIMEText(plain_text, "plain", "utf-8"))
    alt_part.attach(MIMEText(html_content, "html", "utf-8"))
    msg.attach(alt_part)

    # Attach Excel Workbook
    if latest_xlsx and latest_xlsx.exists():
        with open(latest_xlsx, "rb") as f:
            xlsx_data = f.read()
        part_xlsx = MIMEApplication(xlsx_data, Name=latest_xlsx.name)
        part_xlsx["Content-Disposition"] = f'attachment; filename="{latest_xlsx.name}"'
        msg.attach(part_xlsx)
        print(f"Attached Excel workbook: {latest_xlsx.name}")

    # Attach HTML File as well
    with open(latest_html, "rb") as f:
        html_bytes = f.read()
    part_html = MIMEApplication(html_bytes, Name=latest_html.name)
    part_html["Content-Disposition"] = f'attachment; filename="{latest_html.name}"'
    msg.attach(part_html)
    print(f"Attached HTML report: {latest_html.name}")

    # Send Email via SMTP
    print(f"Connecting to SMTP server {smtp_server}:{smtp_port}...")
    try:
        if smtp_port == 465:
            server = smtplib.SMTP_SSL(smtp_server, smtp_port, timeout=30)
            server.ehlo()
        else:
            server = smtplib.SMTP(smtp_server, smtp_port, timeout=30)
            server.ehlo()
            server.starttls()
            server.ehlo()

        server.login(smtp_user, smtp_password)
        server.sendmail(smtp_user, [recipient_email], msg.as_string())
        server.quit()
        print(f"[SUCCESS] TASI Analyst Report successfully emailed to {recipient_email}!")
    except Exception as e:
        print(f"[ERROR] Failed to send email via SMTP: {e}")
        sys.exit(1)


if __name__ == "__main__":
    send_report_email()
