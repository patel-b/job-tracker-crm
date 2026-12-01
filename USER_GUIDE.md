# User guide

## Starting and stopping
- **Mac / Linux:** double-click `start.command`. **Windows:** double-click `start.bat`.
- A terminal window opens, then your browser opens at **http://127.0.0.1:5055**. Bookmark it.
- **Keep the terminal window open** while you use the CRM. Closing it (or pressing Ctrl+C) stops the CRM; everything is already saved.
- On a Mac, if it says the file "can't be opened": right-click `start.command` → **Open** → **Open** (once).

## The sidebar
| Group | Tabs |
|---|---|
| **Overview** | **Dashboard** (everything at a glance) · **Quick Log** (type what happened; Claude files it) |
| **Pipeline** | **Pipeline** (drag-and-drop board) · **Companies** · **Network** (people) · **To Research** |
| **Actions** | **To-Dos** · **Pending** (applied, waiting to hear back) · **Recent Activity** |
| **Tools** | **Outreach Stats** (what outreach works) |

« at the top collapses the sidebar to icons. **Back up now** is at the bottom.

## Stage and Response
Every company has two dropdowns:
- **Status** (the stage): To Research → To Reach Out → Applied → Interviewing → Offer, or **Closed**.
- **Response** (what they've done back): *No reply yet*, *In conversation*, *Rejected* or *Dead end*.

Closed means it's over (rejected, no opening, or never replied). The Response says which.

## Logging what happened (the important habit)
Every time you email, call, message or meet someone, log it. The fastest ways:
- **Quick Log:** type it like a text, e.g. *"Called Jane at Acme today, next step is to send my resume"*.
- **+ Log** on any company or person: date, type, **direction**, what happened, next steps and an optional follow-up date.

Each entry is its own dated record, so your third call never overwrites your first call's notes.
**Direction** feeds the Outreach Stats:
- *I reached out*: an email, call, voicemail, LinkedIn message or text you sent.
- *They replied / reached out*: any answer, including a rejection.
- *Meeting / call held*: a conversation that happened.

## Pages
| Page | What it's for |
|---|---|
| **Dashboard** | 8 key numbers, follow-ups due this week, next to-dos, recent activity and a pipeline summary. |
| **Quick Log** | Type a note; Claude updates the CRM and shows exactly what changed, with **Undo**. |
| **Pipeline** | Drag a company card to another column to change its stage. **Hide / Show** each column; Closed starts hidden. |
| **Companies** | One row per company. **Click any cell to edit it** (it saves on its own). Filter by stage or response. |
| **Network** | Everyone you know: how you know them, company, role, contact details, last contact, follow-up and notes. |
| **Company / person pages** | Every interaction, newest first, with its own notes and next steps. Click to edit; **Delete** hides an entry (tick *Show deleted* to restore it). |
| **To-Dos** | Four columns: Meeting & Interview Prep, Emails & Follow-ups, Research, Other. Tick to finish (see the **Done** tab), drag to recategorize, × to remove. |
| **Pending** | Everything you've applied to, longest wait first. Set the follow-up and auto-close rules here. |
| **Recent Activity** | Everything you've logged, newest first, searchable. |
| **Outreach Stats** | Reply rate by method, touches it takes, which order works, and which weekday replies arrive. |

## Automatic follow-up rules
Each **Applied** company has a clock that starts from your last logged contact, its *Date applied*, or the day it moved to Applied.
- After **14 days** it's flagged for follow-up (Dashboard and Pending).
- After **30 days** it moves to **Closed / Rejected** with a note saying why. Drag it back on the Pipeline if it's still alive.
- Companies *In conversation*, or with a follow-up date in the future, are never auto-closed.
- Change both numbers on the **Pending** page.

## Nothing is ever really deleted
- Every edit is recorded in the **Change log** on each company and person page (old value → new value).
- Archive a company or person to hide it (Archived → Yes). **Show archived** brings it back.
- Deleted log entries and undone Quick Logs are hidden, not erased.

## Backups and your data
- Everything lives in one file: `data/crm.db`. It never leaves your computer.
- **Back up now** (bottom of the sidebar) saves a copy into `backups/`.
- To restore: stop the CRM, copy a file from `backups/` into `data/`, rename it `crm.db`, start the CRM.
- To start over with an empty CRM: stop it, delete `data/crm.db`, start it again.
