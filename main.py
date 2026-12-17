"""Interactive entry point for the C2C outreach pipeline."""
import asyncio
import os
import sys

from client_config import CANDIDATE_ROLES, CLIENTS
from storage import ROOT, initialize, read_rows, upsert_recruiters


def load_environment():
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        pass


def choose_candidate():
    keys = list(CLIENTS)
    print("\nCandidates:")
    for i, key in enumerate(keys, 1): print(f"{i}. {CLIENTS[key]['name']} ({key})")
    try: index = int(input("Select candidate: ")) - 1
    except ValueError: return None
    return keys[index] if 0 <= index < len(keys) else None


def validate():
    print("Configuration check")
    print(f"Python: {sys.version.split()[0]} (requires 3.10+)")
    print(f"Candidates configured: {len(CLIENTS)}")
    for key, candidate in CLIENTS.items():
        roles = CANDIDATE_ROLES.get(key, {}).get("search_roles", [])
        resumes = [p for p in candidate.get("resume_candidates", []) if (ROOT / p).exists()]
        print(f"- {candidate['name']}: {len(roles)} role(s), {len(resumes)} resume file(s)")
    print(f"Gmail credentials: {'configured' if os.getenv('GMAIL_EMAIL') and os.getenv('GMAIL_APP_PASSWORD') else 'missing (needed for live mail)'}")
    print(f"LinkedIn session: {'present' if (ROOT / 'session.json').exists() else 'missing (needed for search)'}")


def run_scrape(key):
    roles = CANDIDATE_ROLES.get(key, {}).get("search_roles", [])
    if not roles:
        print("No roles configured for this candidate."); return
    import linkedin_scraper
    collected = []
    for role in roles:
        print(f"Searching: {role}")
        collected.extend(asyncio.run(linkedin_scraper.scrape(role, exclusions=CANDIDATE_ROLES[key].get("exclusion_keywords", []))))
    total = upsert_recruiters(collected)
    print(f"Collected {len(collected)} result(s); database now has {total} lead(s). Review recruiters.csv.")


def menu():
    load_environment()
    initialize()
    options = [
        "Validate setup", "Set up LinkedIn login session", "Scrape configured roles",
        "Review pending leads", "Send outreach (test mode)", "Send outreach (live)",
        "Sync Gmail replies", "Send eligible follow-ups (test mode)",
        "Send eligible follow-ups (live)", "Generate analytics report", "Exit",
    ]
    while True:
        print("\n=== C2C Outreach Automation ===")
        for i, label in enumerate(options, 1): print(f"{i}. {label}")
        choice = input("Choose: ").strip()
        try:
            if choice == "1": validate()
            elif choice == "2":
                from linkedin_login import run
                run()
            elif choice == "3":
                key = choose_candidate()
                if key: run_scrape(key)
            elif choice == "4":
                for row in read_rows(ROOT / "recruiters.csv"):
                    if row.get("email_sent_status") == "pending": print(f"{row.get('recruiter_name')} <{row.get('recruiter_email')}> | {row.get('role')} | {row.get('post_url')}\n  {row.get('job_description','')[:260]}")
            elif choice in {"5", "6"}:
                key = choose_candidate()
                if key:
                    import gmail_sender
                    gmail_sender.send_pending(key, CLIENTS[key], live=(choice == "6"))
            elif choice == "7":
                from imap_reply_detector import check_replies
                check_replies()
            elif choice in {"8", "9"}:
                from followup_sender import send_followups
                send_followups(live=(choice == "9"))
            elif choice == "10":
                from analytics import generate_report
                generate_report()
            elif choice == "11": break
            else: print("Choose a listed option.")
        except KeyboardInterrupt:
            print("\nCancelled.")
        except Exception as exc:
            print(f"Operation failed: {exc}")


if __name__ == "__main__":
    menu()
