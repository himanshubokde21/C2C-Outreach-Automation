"""Gmail SMTP outreach with explicit live-send approval and duplicate protection."""
import os
import smtplib
import ssl
import time
from datetime import datetime
from email.message import EmailMessage
from email.utils import make_msgid

from storage import HISTORY_FIELDS, ROOT, read_rows, write_rows

JD_KEYWORDS = "Java Spring Boot Hibernate Microservices REST API AWS Azure GCP Docker Kubernetes PostgreSQL MySQL MongoDB Kafka Python React Angular TypeScript JavaScript .NET C# SQL Jenkins Git Terraform Redis DynamoDB CI/CD Linux Agile Scrum GraphQL Node.js Go Ruby Oracle Snowflake Databricks Spark Airflow Tableau Power BI machine learning data engineering cybersecurity Salesforce DevOps API design system design HTML CSS Vue Next.js Flask Django FastAPI AWS Lambda S3 EC2 IAM EKS Azure DevOps OAuth Jira Maven Gradle JUnit Selenium Cypress".lower().split()


def _message(row, candidate, attachment, cc=(), bcc=()):
    email = os.getenv("GMAIL_EMAIL", "")
    if not email or not os.getenv("GMAIL_APP_PASSWORD"):
        raise RuntimeError("Set GMAIL_EMAIL and GMAIL_APP_PASSWORD in .env")
    words = [w for w in JD_KEYWORDS if w in row.get("job_description", "").lower()][:3]
    hook = ("My experience with " + ", ".join(words) + " aligns with this opportunity.") if words else "My experience appears relevant to this opportunity."
    msg = EmailMessage()
    msg["From"] = email
    msg["To"] = row["recruiter_email"]
    if cc:
        msg["Cc"] = ", ".join(cc)
    msg["Bcc"] = ", ".join(bcc) if bcc else os.getenv("ADMIN_EMAIL", email)
    msg["Subject"] = f"{row.get('role', 'Contract opportunity')} - C2C candidate"
    msg["Message-ID"] = make_msgid()
    msg.set_content(f"Hello {row.get('recruiter_name') or 'there'},\n\n{hook}\n\nI am representing {candidate['name']} for the {row.get('role', 'contract')} opportunity. Would you be open to discussing the C2C engagement?\n\nBest regards,\n{candidate['name']}\n{candidate.get('phone', '')}")
    if attachment:
        attachment = str(attachment)
        with open(attachment, "rb") as f:
            data = f.read()
        is_pdf = attachment.lower().endswith(".pdf")
        subtype = "pdf" if is_pdf else "vnd.openxmlformats-officedocument.wordprocessingml.document"
        extension = ".pdf" if is_pdf else ".docx"
        filename = f"{candidate['name'].replace(' ', '_')}_Resume_{int(time.time())}{extension}"
        msg.add_attachment(data, maintype="application", subtype=subtype, filename=filename)
    return msg


def send_pending(candidate_key, candidate, role=None, live=False):
    rows = read_rows(ROOT / "recruiters.csv")
    history = read_rows(ROOT / "email_sent_history.csv")
    sent_pairs = {(x.get("recruiter_email", "").lower(), x.get("candidate", "").lower()) for x in history if x.get("email_sent_status") == "sent"}
    pending = [r for r in rows if r.get("email_sent_status") == "pending" and r.get("recruiter_email") and (not role or r.get("role") == role) and (r["recruiter_email"].lower(), candidate["name"].lower()) not in sent_pairs]
    if not pending:
        print("No eligible pending contacts.")
        return
    for i, row in enumerate(pending, 1):
        print(f"{i}. {row.get('recruiter_name')} <{row['recruiter_email']}> | {row.get('role')} | {row.get('post_url')}")
    if not live:
        print("Test mode: no email will be sent.")
        return
    if input("Type SEND to transmit the listed emails: ").strip() != "SEND":
        print("Cancelled.")
        return
    resume = next((ROOT / x for x in candidate.get("resume_candidates", []) if (ROOT / x).is_file()), None)
    try:
        server = smtplib.SMTP("smtp.gmail.com", 587, timeout=30)
        server.ehlo(); server.starttls(context=ssl.create_default_context()); server.ehlo()
        server.login(os.environ["GMAIL_EMAIL"], os.environ["GMAIL_APP_PASSWORD"])
    except Exception:
        try:
            server = smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context(), timeout=30)
            server.login(os.environ["GMAIL_EMAIL"], os.environ["GMAIL_APP_PASSWORD"])
        except Exception:
            raise
    try:
        for row in pending:
            msg = _message(row, candidate, resume, [x for x in (candidate.get("email"), os.getenv("TEAM_LEAD_EMAIL")) if x], [os.getenv("ADMIN_EMAIL", "")])
            try:
                server.send_message(msg)
                status = "sent"
                message_id = msg["Message-ID"]
            except Exception as exc:
                status, message_id = "failed", ""
                print(f"Failed {row['recruiter_email']}: {exc}")
            history.append({"recruiter_name": row.get("recruiter_name"), "recruiter_email": row["recruiter_email"], "role": row.get("role"), "post_url": row.get("post_url"), "candidate": candidate["name"], "email_sent_status": status, "timestamp": datetime.now().astimezone().isoformat(timespec="seconds"), "subject": msg["Subject"], "message_id": message_id, "followup_count": "0", "last_followup_at": "", "replied": "0"})
            if status == "sent":
                row["email_sent_status"] = "sent"
            time.sleep(3)
    finally:
        server.quit()
    write_rows(ROOT / "email_sent_history.csv", history, HISTORY_FIELDS)
    from storage import RECRUITER_FIELDS
    write_rows(ROOT / "recruiters.csv", rows, RECRUITER_FIELDS)
