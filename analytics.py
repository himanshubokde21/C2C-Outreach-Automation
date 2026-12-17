"""Generate a self-contained local HTML outreach dashboard."""
from collections import Counter
from html import escape

from storage import ROOT, read_rows


def generate_report():
    leads = read_rows(ROOT / "recruiters.csv")
    history = read_rows(ROOT / "email_sent_history.csv")
    sent = [x for x in history if x.get("email_sent_status") == "sent"]
    counts = Counter(x.get("email_sent_status", "unknown") for x in leads)
    replied = sum(x.get("replied") == "1" for x in sent)
    rows = "".join(f"<tr><td>{escape(x.get('recruiter_name',''))}</td><td>{escape(x.get('recruiter_email',''))}</td><td>{escape(x.get('role',''))}</td><td>{escape(x.get('email_sent_status',''))}</td><td>{escape(x.get('timestamp',''))}</td></tr>" for x in history[-100:])
    report = f'''<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>C2C Outreach Analytics</title><style>
body{{margin:0;background:#0b1020;color:#e8edf7;font:15px system-ui,sans-serif;padding:32px}}h1{{color:#fff}}.cards{{display:flex;gap:16px;flex-wrap:wrap}}.card{{background:#151e33;border:1px solid #293653;border-radius:12px;padding:20px;min-width:150px}}.n{{font-size:30px;color:#72d6c1}}table{{margin-top:28px;border-collapse:collapse;width:100%}}td,th{{text-align:left;padding:12px;border-bottom:1px solid #293653}}th{{color:#aab8d1}}a{{color:#72d6c1}}</style></head><body><h1>C2C Outreach Analytics</h1><p>Local report · {len(leads)} collected leads · {len(history)} outreach records</p><div class="cards"><div class="card">Leads<div class="n">{len(leads)}</div></div><div class="card">Emails sent<div class="n">{len(sent)}</div></div><div class="card">Replies<div class="n">{replied}</div></div><div class="card">Reply rate<div class="n">{(replied/len(sent)*100 if sent else 0):.1f}%</div></div><div class="card">Pending leads<div class="n">{counts.get('pending',0)}</div></div></div><h2>Recent outreach</h2><table><thead><tr><th>Recruiter</th><th>Email</th><th>Role</th><th>Status</th><th>Timestamp</th></tr></thead><tbody>{rows}</tbody></table></body></html>'''
    path = ROOT / "analytics_report.html"
    path.write_text(report, encoding="utf-8")
    print(f"Wrote {path}")
    return path
