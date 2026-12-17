"""Sync reply flags from Gmail INBOX using IMAP SSL."""
import email
import imaplib
import os
from datetime import datetime, timedelta
from email.utils import parseaddr

from storage import HISTORY_FIELDS, ROOT, read_rows, write_rows


def check_replies():
    rows = read_rows(ROOT / "email_sent_history.csv")
    if not rows:
        print("No outreach history to sync."); return 0
    pending = [r for r in rows if r.get("email_sent_status") == "sent" and r.get("replied") != "1"]
    dates = [r.get("timestamp", "")[:10] for r in pending if r.get("timestamp")]
    since = min(dates) if dates else (datetime.now() - timedelta(days=30)).date().isoformat()
    date_obj = datetime.strptime(since, "%Y-%m-%d")
    search_date = date_obj.strftime("%d-%b-%Y")
    client = imaplib.IMAP4_SSL("imap.gmail.com", 993)
    try:
        client.login(os.environ["GMAIL_EMAIL"], os.environ["GMAIL_APP_PASSWORD"])
        client.select("INBOX", readonly=True)
        _, data = client.search(None, "SINCE", search_date)
        senders = set()
        for msg_id in (data[0].split() if data and data[0] else []):
            _, chunks = client.fetch(msg_id, "(BODY.PEEK[HEADER.FIELDS (FROM)])")
            for chunk in chunks:
                if isinstance(chunk, tuple):
                    address = parseaddr(email.message_from_bytes(chunk[1]).get("From", ""))[1].lower()
                    if address: senders.add(address)
        changed = 0
        for row in rows:
            if row.get("email_sent_status") == "sent" and row.get("recruiter_email", "").lower() in senders and row.get("replied") != "1":
                row["replied"] = "1"; changed += 1
        write_rows(ROOT / "email_sent_history.csv", rows, HISTORY_FIELDS)
        print(f"Marked {changed} recruiter(s) as replied.")
        return changed
    finally:
        try: client.logout()
        except Exception: pass
