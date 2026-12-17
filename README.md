# C2C Recruitment Outreach Automation

A local Windows command-line application for organizing recruiter leads, reviewing outreach, and tracking replies. Live outreach is deliberately gated: records are collected for review first, sending requires an explicit `SEND` confirmation, and credentials are read from `.env`.

## Setup

Use Python 3.10 or newer. Create a virtual environment, install `requirements.txt`, then run `playwright install chromium`. Copy `.env.example` to `.env` and configure only the services you intend to use. Add client resumes under `clients/` and edit `client_config.py`.

Run `python main.py` for the menu. Start with **Validate setup** and **Analytics**. LinkedIn login stores a local Playwright session in `session.json`; use it only with an account you control and follow LinkedIn's terms. Search and sending are separate steps. Review `recruiters.csv` before approving any live email.

## Data and safety

CSV files are local databases. `recruiters.csv` stores collected posts; `email_sent_history.csv` stores outreach, message IDs, follow-ups, and reply flags. Back up both before manual edits. Never commit `.env`, `session.json`, or client resumes. Test mode prints messages without transmitting them. SMTP sends require the exact confirmation `SEND`.

Resume tailoring is optional and requires an available AI API key. The source resume is never overwritten; generated files go to `scratch/`. Word-to-PDF conversion requires Microsoft Word on Windows. Without that, the application can still track leads and perform non-document workflows.

## Features

- Candidate and role configuration, CSV schema migration, and duplicate-aware lead storage.
- Optional Playwright LinkedIn search, location/domain/bench filtering, and email extraction.
- Optional AI resume tailoring, Gmail SMTP outreach, IMAP reply synchronization, and threaded follow-ups.
- Local HTML analytics report.

This tool does not guarantee that a lead is a recruiter or that a post is still open. Verify records before contacting anyone and respect applicable platform rules and email laws.
