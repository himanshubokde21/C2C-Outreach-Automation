"""Send one threaded follow-up to eligible unreplied outreach records."""
import os
import smtplib
import ssl
from datetime import datetime, timedelta
from email.message import EmailMessage
from email.utils import make_msgid

from storage import HISTORY_FIELDS, ROOT, read_rows, write_rows


def send_followups(days=7, live=False):
    rows = read_rows(ROOT / "email_sent_history.csv")
    cutoff = (datetime.now().astimezone() - timedelta(days=days)).date()
    eligible = []
    for row in rows:
        try: sent_date = datetime.fromisoformat(row["timestamp"]).date()
        except Exception: continue
        if row.get("email_sent_status") == "sent" and row.get("followup_count", "0") == "0" and row.get("replied") != "1" and sent_date <= cutoff and row.get("message_id"):
            eligible.append(row)
    for row in eligible:
        print(f"{row.get('candidate')} -> {row.get('recruiter_email')} ({row.get('role')})")
    if not eligible: print("No eligible follow-ups."); return
    if not live: print("Test mode: no follow-ups sent."); return
    if input("Type SEND to send these follow-ups: ").strip() != "SEND": print("Cancelled."); return
    server = smtplib.SMTP("smtp.gmail.com", 587, timeout=30)
    server.ehlo(); server.starttls(context=ssl.create_default_context()); server.login(os.environ["GMAIL_EMAIL"], os.environ["GMAIL_APP_PASSWORD"])
    try:
        for row in eligible:
            msg = EmailMessage(); msg["From"] = os.environ["GMAIL_EMAIL"]; msg["To"] = row["recruiter_email"]
            msg["Subject"] = row.get("subject", "Opportunity") if row.get("subject", "").lower().startswith("re:") else "Re: " + row.get("subject", "Opportunity")
            msg["In-Reply-To"] = row["message_id"]; msg["References"] = row["message_id"]; msg["Message-ID"] = make_msgid()
            msg.set_content(f"Following up on my note regarding the {row.get('role', 'contract')} opportunity. Please let me know if {row.get('candidate', 'the candidate')} might be a fit.")
            server.send_message(msg); row["followup_count"] = "1"; row["last_followup_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    finally: server.quit()
    write_rows(ROOT / "email_sent_history.csv", rows, HISTORY_FIELDS)
