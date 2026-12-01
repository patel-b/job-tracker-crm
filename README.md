
# Job Search CRM

A personal CRM to keep your job search organized, all in one place.

Keep track of companies you're interested in, people you've spoken to, applications, calls, emails, follow-ups and everything in between. See where things stand without having to dig through spreadsheets, emails or LinkedIn messages.

You can also use Quick Log to type something like *"Met Jane from Acme on 11/3, next step is to send my resume"* and Claude will update your CRM for you.

Originally built for my own GTM / BDR / SDR job search, but it works for pretty much any role.

## Features

- **Dashboard:** See your key numbers, upcoming follow-ups, next to-dos and overall job search pipeline in one place.
- **Quick Log:** Log calls, emails, meetings and other updates in plain English. Claude figures out what needs to be updated, creates follow-up tasks and shows you the changes before applying them. You can undo changes too.
- **Pipeline board:** Move companies through To Research → To Reach Out → Applied → Interviewing → Offer → Closed.
- **Companies & Network:** Keep track of companies and the people you've connected with. Both have searchable, filterable tables that you can edit directly.
- **Interaction history:** Every call, email, LinkedIn message and meeting gets its own dated entry, including notes and next steps.
- **To-Dos:** Organize tasks into Meeting & Interview Prep, Emails & Follow-ups, Research and Other. Tasks are sorted into the right category automatically.
- **Follow-up reminders:** Applications without a response get flagged after 14 days and automatically closed after 30 days. Both timelines are customizable.
- **Outreach Stats:** Track reply rates by outreach method, how many touches it takes to get a response, which outreach sequences work best and which days get the most replies.
- **Change history:** Every edit is recorded. Deleting something only hides it, so you don't accidentally lose your history.

## Your data stays on your computer

The CRM runs locally on your computer at `http://127.0.0.1:5055` and stores your information in a single database file: `data/crm.db`.

Nothing gets uploaded to a server. This GitHub repository doesn't contain any personal job search data. Every new installation starts with an empty CRM.

## Getting started

**What you'll need:** Python 3.9 or newer (Mac, Windows or Linux).

1. **Download the project:** Click **Code → Download ZIP** above and unzip the folder. You can also use **Use this template** to create your own copy.
2. **Start the CRM:**
   - **Mac / Linux:** Double-click `start.command`.
     - If macOS says it can't be opened, right-click → **Open** → **Open**. You only need to do this once.
   - **Windows:** Double-click `start.bat`.
3. **That's it!** The first launch takes around 30 seconds to set everything up. Your browser should open automatically.

**Keep the terminal window open** while using the CRM. You'll see a development server warning in that window. That's normal since the app runs locally on your computer.

**Want to try it with sample data?** With the CRM stopped, open a terminal in the project folder and run:

```bash
.venv/bin/python demo_data.py
```

On Windows: `.venv\Scripts\python demo_data.py`.

To clear the sample data, stop the CRM and delete `data/crm.db`.

## Setting up Quick Log (optional)

Quick Log uses **Claude Code** with your own **Claude subscription**. You don't need an API key.

1. **Install Claude Code.** Any of these works:
   - On Mac, the Claude desktop app already includes it.
   - Or install it through the terminal: `npm install -g @anthropic-ai/claude-code` (see Anthropic's Claude Code docs for other options).
2. **Sign in to your Claude account:**
   - **Mac / Linux:** Double-click `sign in to Claude.command`.
   - **Windows:** Open a terminal, run `claude`, type `/login` and choose your Claude account.

Everything else in the CRM works without Claude Code.

## LinkedIn outreach skill (optional, for Claude Code)

There's also a Claude Code skill in `.claude/skills/linkedin-job-outreach/` that drafts ~200-character LinkedIn notes and logs them in your CRM.

To use it, copy `SKILL.template.md` to `SKILL.md` in the same folder and fill in **My background**.

Your `SKILL.md` is in `.gitignore`, so your personal details are never published.

## Where things are

| Path | What it does |
|---|---|
| `app.py` | Main web app (pages and the small API they use) |
| `db.py` | Database setup, stages, responses and change history |
| `quick_update.py` | Quick Log: asks Claude to read your note, then applies and undoes changes |
| `stale.py` | Handles the 14 / 30-day follow-up and auto-close rules |
| `kpis.py` | Calculates Outreach Stats |
| `templates/`, `static/` | Page templates, styles and browser code |
| `demo_data.py` | Loads made-up example data into an empty CRM |
| `data/`, `backups/` | Your database and backups, created on first run (never published) |

Want to change the stages, responses or to-do columns? Edit the lists at the top of `db.py`.

## Questions

**Can I host this online or share it with other people?**

Not as-is. The CRM was designed to run locally on one person's computer. There's no login system, the database is a local file and Quick Log uses your own Claude Code sign-in. A hosted, multi-user version would need accounts, an online database and an API key.

**Is my data private?**

The app only listens on your own computer (`127.0.0.1`), so other people on your network can't access it through the app. Your CRM data stays in your local database file.

See **[USER_GUIDE.md](USER_GUIDE.md)** for details on how each page works.

## License

MIT. See [LICENSE](LICENSE) for details. Feel free to use, copy and modify it.
