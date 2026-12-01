---
name: linkedin-job-outreach
description: Use when I've applied (or am applying) to a job and want a ~200-character LinkedIn message to someone at the company. Drafts the note, counts characters in code, and logs the outreach in my Job Search CRM once I confirm I'm sending it.
---

# LinkedIn job-application outreach (200 characters)

## Always ask first
Before drafting, ask me for both if I haven't given them:
1. Who I'm pinging: a name or LinkedIn URL
2. The company name or the job: a posting URL, pasted job description, or company + role title

Don't draft with placeholders.

## Steps
1. **Check my CRM first.** The CRM is the folder that contains this `.claude` folder (`data/crm.db`).
   See what I already know about this person and company. Have I contacted them before? What did my notes say? Are they marked as someone to contact first, or last?
   ```bash
   sqlite3 data/crm.db "SELECT p.name, p.role, p.notes, c.name, c.status FROM people p LEFT JOIN companies c ON c.id=p.company_id WHERE p.name LIKE '%<name>%' OR c.name LIKE '%<company>%';"
   ```
2. **Read the job description.** If the page is cut off, search the company plus the exact role title to find a full copy.
3. **Pull out the 2 or 3 things the role is really about.**
4. **Look up the recipient:** their role, schools, past companies and any mutual connections.
   LinkedIn usually needs me to be signed in. If you can't see their profile, ask me to paste the key details instead of guessing.
5. **Draft the message** using the structure below.
6. **Count the characters in code.** It must be 200 or under:
   ```bash
   python3 -c 'import sys; print(len(sys.argv[1]))' "<message>"
   ```
   Show me the message and its character count. If it's over 200, trim and count again.
7. **Log it once I confirm I'm sending it.** Don't log drafts.
   Record who, company, role, today's date, and that it was via LinkedIn. Set a follow-up for one week out:
   ```bash
   python3 .claude/skills/linkedin-job-outreach/log_outreach.py \
     --person "<Full Name>" --company "<Company>" --role "<Role title>" \
     --message "<the exact message sent>" [--linkedin "<profile URL>"] [--job-link "<posting URL>"] [--applied]
   ```
   Add `--applied` if I've applied to the role. That moves the company to "Applied" if it's at an earlier stage.
   The script adds the person or company if they're new, and adds a dated "LinkedIn" interaction. It never deletes or overwrites anything; every change goes into the CRM's change log.
   Then tell me what was logged and the follow-up date.

## Structure
1. **Greeting:** "Hi [First name]!" and keep going on the same line.
2. **Intro:** "I'm [your first name], [my one-line credential and current role]."
3. **Hook:** lead with what we share: a company we both worked at, a school, or a strong mutual connection.
   If we share nothing, use one sentence of relevant experience and why I'm interested in the company.
4. **Close:** "I just applied to the [role] role and would love to chat!", or that I'd love to join their team.

## My background to draw from
<!-- TEMPLATE: replace everything in this section with your own background, then rename this file to SKILL.md -->

### Main pitch
<!-- Your strongest proof point: a project, result or experience. Lead with it by default. -->
- **What I did:** …
- **Result:** …

Short versions that fit in 200 characters (pick one, don't stack them):
- "…"
- "…"

### Other experience
- **Current:** <role> at <company>
- **Before that:** <role> at <company>
- **Education:** <degree, school>

Pick the one credential that best fits the role and the person. For example:
- the main pitch for most roles,
- a shared school or past company when the recipient has one too.

## Style rules
- **200 characters max, counted in code.** Never estimate.
- Warm, plain language; nothing that sounds like a pitch.
- Don't tell people things about their own company.
- If it's over 200, trim filler words before cutting substance.
- If there are good alternatives (for example, a school hook vs. an experience hook), show me 2 options, each with its character count.
