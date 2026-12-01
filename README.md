# Job Search CRM

A simple, private CRM for your job search that runs on your own computer.
Track companies, people, every call and email, follow-ups and to-dos, and see which outreach actually gets replies.
Type *"Met Jane from Acme on 11/3, next step is to send my resume"* and Claude files it for you.

Built for GTM / BDR / SDR-style job searches, but it works for any role.

## Features
- **Dashboard**: the 8 numbers that matter, follow-ups due this week, next to-dos and your pipeline, on one screen.
- **Quick Log**: write what happened in plain English. Claude updates the right people and companies, logs the interaction, sets next steps and to-dos, and shows you every change with **Undo**.
- **Pipeline board**: drag companies between To Research → To Reach Out → Applied → Interviewing → Offer → Closed.
- **Companies & Network**: spreadsheet-style tables you can edit in place, with search and filters.
- **Every interaction kept**: each call, email, message and meeting is its own dated entry with its own next steps.
- **To-Dos board**: Meeting & Interview Prep, Emails & Follow-ups, Research, Other. New tasks are sorted automatically.
- **Pending + automatic follow-ups**: applications with no reply get flagged at 14 days and closed at 30 (you choose the numbers).
- **Outreach Stats**: reply rate by method, how many touches it takes, which order works, and which weekday replies come in.
- **Nothing is lost**: every edit goes in a change log; "delete" only hides.

## Your data stays on your computer
The CRM runs only on your machine (`http://127.0.0.1:5055`) and stores everything in one file, `data/crm.db`.
Nothing is uploaded anywhere. This repository contains **no data**: the first time you start it, you get an empty CRM.

## Get started
**You need:** Python 3.9 or newer (Mac, Windows or Linux).

1. **Download it:** click **Code → Download ZIP** above (or **Use this template** to make your own copy), then unzip it.
2. **Start it:**
   - **Mac / Linux:** double-click `start.command`.
     If macOS says it "can't be opened", right-click it → **Open** → **Open** (once).
   - **Windows:** double-click `start.bat`.
3. The first run takes about 30 seconds to set up. Then your browser opens to your CRM.
   **Keep the terminal window open** while you use it.
   (The window shows a "development server" warning. That's normal for an app that only runs on your own computer.)

**Want to see it with example data first?** With the CRM stopped, run this once in the project folder:
```bash
.venv/bin/python demo_data.py
```
(Windows: `.venv\Scripts\python demo_data.py`.) To clear it later, stop the CRM and delete `data/crm.db`.

## Set up Quick Log (optional)
Quick Log uses **Claude Code** signed in with your own **Claude subscription**. No API key is needed or used.

1. Install Claude Code. Any of these works:
   - On a Mac, the **Claude desktop app** already includes it.
   - Or install it from the terminal: `npm install -g @anthropic-ai/claude-code` (see Anthropic's Claude Code docs for other options).
2. Sign in once:
   - **Mac / Linux:** double-click `sign in to Claude.command`.
   - **Windows:** open a terminal, run `claude`, type `/login`, and choose your Claude account.

Everything else in the CRM works without it.

## LinkedIn outreach skill (optional, for Claude Code)
`.claude/skills/linkedin-job-outreach/` is a Claude Code skill that drafts ~200-character LinkedIn notes and logs them in this CRM.
To use it, copy `SKILL.template.md` to `SKILL.md` in the same folder and fill in **My background**.
Your `SKILL.md` is in `.gitignore`, so your personal details are never published.

## Where things are
| Path | What it is |
|---|---|
| `app.py` | the web app (pages and the small API they use) |
| `db.py` | database setup, stages, responses and the change log |
| `quick_update.py` | Quick Log: asks Claude to read your note, then applies and undoes changes |
| `stale.py` | the 14 / 30-day follow-up and auto-close rules |
| `kpis.py` | the Outreach Stats calculations |
| `templates/`, `static/` | the pages, styles and browser code |
| `demo_data.py` | loads made-up example data into an empty CRM |
| `data/`, `backups/` | **your** database and backups, created on first run (never published) |

To change the stages, responses or to-do columns, edit the lists at the top of `db.py`.

## Questions
**Can I host this online for everyone?**
Not as-is. It's designed to run privately on each person's own computer: there's no login, the database is a local file, and Quick Log uses your own Claude Code sign-in. A hosted, multi-user version would need accounts, an online database and an API key.

**Is it safe?** It only listens on your own computer (`127.0.0.1`), so other people on your network can't open it.

See **[USER_GUIDE.md](USER_GUIDE.md)** for how each page works.

## License
MIT. See [LICENSE](LICENSE): free to use, copy and change.
