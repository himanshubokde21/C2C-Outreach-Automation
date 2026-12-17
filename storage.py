"""CSV persistence with schema upgrades and atomic rewrites."""
import csv
import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RECRUITER_FIELDS = ["recruiter_name", "recruiter_email", "role", "post_url", "job_description", "email_sent_status", "timestamp"]
HISTORY_FIELDS = ["recruiter_name", "recruiter_email", "role", "post_url", "candidate", "email_sent_status", "timestamp", "subject", "message_id", "followup_count", "last_followup_at", "replied"]


def read_rows(path):
    path = Path(path)
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write_rows(path, rows, fields):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name, suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            for row in rows:
                writer.writerow({key: row.get(key, "") for key in fields})
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def migrate(path, fields):
    rows = read_rows(path)
    write_rows(path, rows, fields)


def initialize():
    migrate(ROOT / "recruiters.csv", RECRUITER_FIELDS)
    migrate(ROOT / "email_sent_history.csv", HISTORY_FIELDS)


def upsert_recruiters(incoming):
    path = ROOT / "recruiters.csv"
    rows = read_rows(path)
    known = {(r.get("recruiter_email", "").lower(), r.get("post_url", "")) for r in rows}
    for item in incoming:
        key = (item.get("recruiter_email", "").lower(), item.get("post_url", ""))
        if key not in known:
            rows.append(item)
            known.add(key)
    write_rows(path, rows, RECRUITER_FIELDS)
    return len(rows)
