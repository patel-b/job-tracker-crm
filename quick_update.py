"""Quick Log: type a sentence, Claude reads it, the CRM updates itself, and you can Undo.

Uses Claude Code (`claude -p`) signed in with your Claude subscription. Any API key in the
environment is removed before calling it, so this never bills a paid API key.

Claude only *reads* the text and returns JSON describing what it found. This file decides
what to change, using the CRM's own rules (match existing names, never delete, log
everything). Each Quick Log entry stores its exact changes so Undo can reverse them:
  * new person / company / to-do  -> archived (hidden, not deleted)
  * new interaction                -> marked "undone" (kept, shown crossed out)
  * changed field                  -> set back to its old value (if you haven't edited it since)
"""
import glob
import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import date, datetime

import db


class QuickUpdateError(Exception):
    pass


class NotSignedIn(QuickUpdateError):
    pass


# ------------------------------------------------------------------ calling Claude
def find_claude():
    """The `claude` program: on PATH, the usual install spots, or the copy inside the Claude desktop app."""
    cands = [shutil.which("claude"), os.path.expanduser("~/.local/bin/claude"),
             os.path.expanduser("~/.claude/local/claude"), "/opt/homebrew/bin/claude", "/usr/local/bin/claude"]
    bundled = glob.glob(os.path.expanduser(
        "~/Library/Application Support/Claude/claude-code/*/*/claude.app/Contents/MacOS/claude"))
    cands += sorted(bundled, key=os.path.getmtime, reverse=True)
    for c in cands:
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


def run_claude(prompt, model="sonnet", timeout=180):
    exe = find_claude()
    if not exe:
        raise QuickUpdateError("Couldn't find Claude Code on this computer. Install it (see the README), "
                               "or install the Claude desktop app, then try again.")
    env = dict(os.environ)
    for k in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL"):
        env.pop(k, None)                      # subscription only - never a paid API key
    with tempfile.TemporaryDirectory() as empty_dir:   # run somewhere with no files to look at
        try:
            out = subprocess.run([exe, "-p", prompt, "--output-format", "json", "--model", model],
                                 cwd=empty_dir, env=env, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise QuickUpdateError("Claude took too long to answer. Try again.")
    try:
        data = json.loads(out.stdout)
    except ValueError:
        raise QuickUpdateError("Unexpected reply from Claude Code: %s" % (out.stdout or out.stderr)[:300])
    result = data.get("result") or ""
    if data.get("is_error"):
        if "log" in result.lower() and "in" in result.lower():
            raise NotSignedIn(result)
        raise QuickUpdateError("Claude Code error: %s" % result[:300])
    return result


# ------------------------------------------------------------------ the prompt
PROMPT = """You turn a short note about my job search into structured CRM updates. Reply with ONLY a JSON object, no other text.

Today is {today}. Dates like "11/3" mean month/day: use the most recent such date that is not in the future,
unless the note clearly talks about the future ("next Tuesday", "on 12/1 I'll..."). Output dates as YYYY-MM-DD.

People already in my CRM (name — company):
{people}

Companies already in my CRM:
{companies}

If the note refers to someone/something above, use the name EXACTLY as listed (fix nicknames/typos: "Jane" at Acme -> the listed "Jane Doe").
Only include things the note actually says. Leave a field as "" when the note doesn't say it.

JSON shape:
{{
  "summary": "one short line describing the update",
  "companies": [{{"name": "", "status": "", "response": "", "next_step": "", "follow_up": "", "roles": "", "sector": "", "location": "", "notes": ""}}],
  "people": [{{"name": "", "company": "", "role": "", "email": "", "phone": "", "linkedin": "", "how_known": "", "follow_up": "", "notes": ""}}],
  "interactions": [{{"date": "", "kind": "", "direction": "", "summary": "", "next_steps": "", "person": "", "company": ""}}],
  "todos": [{{"title": "", "due_date": "", "company": ""}}]
}}

Rules:
- status must be one of: {statuses} (only set it if the note implies a stage change, e.g. "applied", "got an interview", "got an offer").
- response must be one of: {responses} (e.g. "they rejected me" -> Rejected, "no reply yet" -> No reply yet, "we're talking" -> In conversation).
- interaction kind must be one of: {kinds}.
- interaction direction: "out" = I reached out (sent an email, called, left a voicemail, messaged), "in" = they replied
  or reached out to me (including rejections and scheduling emails), "both" = a meeting / call / interview that actually happened.
- Any contact that happened (met, called, emailed, messaged, interviewed) is an interaction, dated when it happened.
- "Next step is X" -> put X in that interaction's next_steps, set the company's next_step to X, AND add a to-do for it.
- Keep an interaction's summary to what happened; put what happens next in its next_steps.
- List every company mentioned in "companies" and every person in "people", even if nothing else about them changes.
- Write summaries in plain first-person shorthand, e.g. "Met with Jane Doe; next step: send resume".

The note:
\"\"\"{text}\"\"\"
"""


def build_prompt(conn, text):
    people = conn.execute("SELECT p.name, COALESCE(c.name, p.company_name, '') AS company FROM people p "
                          "LEFT JOIN companies c ON c.id=p.company_id WHERE p.archived=0 ORDER BY p.name").fetchall()
    comps = conn.execute("SELECT name FROM companies WHERE archived=0 ORDER BY name").fetchall()
    return PROMPT.format(
        today=date.today().isoformat(),
        people="\n".join("- %s — %s" % (r["name"], r["company"]) for r in people) or "(none)",
        companies=", ".join(r["name"] for r in comps) or "(none)",
        statuses=", ".join(db.STATUSES), responses=", ".join(r for r in db.RESPONSES if r),
        kinds=", ".join(db.INTERACTION_KINDS), text=text.strip())


def extract_json(s):
    s = s.strip()
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s)
    m = re.search(r"\{.*\}", s, re.S)
    if not m:
        raise QuickUpdateError("Claude didn't return any updates. Try rewording the note.")
    return json.loads(m.group(0))


# ------------------------------------------------------------------ applying
def norm(s):
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def valid_date(s):
    try:
        return datetime.strptime((s or "").strip(), "%Y-%m-%d").date().isoformat()
    except ValueError:
        return ""


class Applier:
    def __init__(self, conn):
        self.conn = conn
        self.changes = []     # what Undo needs

    def log(self, **c):
        self.changes.append(c)

    def set(self, table, rid, field, value, label):
        old = self.conn.execute("SELECT %s FROM %s WHERE id=?" % (field, table), (rid,)).fetchone()[0]
        if db.update_field(self.conn, table, rid, field, value):
            self.log(op="set", table=table, id=rid, field=field, old=old, new=value, label=label)

    def create(self, table, label, **fields):
        rid = db.insert(self.conn, table, **fields)
        self.log(op="create", table=table, id=rid, label=label)
        return rid

    # -- lookups
    def find_company(self, name):
        if not name:
            return None
        r = self.conn.execute("SELECT * FROM companies ORDER BY archived, id").fetchall()
        for c in r:
            if norm(c["name"]) == norm(name):
                return c
        return None

    def company_id(self, name, create=True):
        if not name:
            return None
        c = self.find_company(name)
        if c:
            if c["archived"]:
                self.set("companies", c["id"], "archived", 0, "Un-archived company %s" % c["name"])
            return c["id"]
        if not create:
            return None
        return self.create("companies", "Added new company: %s" % name.strip(), name=name.strip(), status="To Research")

    def find_person(self, name, company_id=None):
        rows = self.conn.execute("SELECT * FROM people ORDER BY archived, id").fetchall()
        exact = [p for p in rows if norm(p["name"]) == norm(name)]
        if exact:
            same_co = [p for p in exact if company_id and p["company_id"] == company_id]
            return (same_co or exact)[0]
        first = (name or "").split()[0] if name and " " not in name.strip() else None
        if first and company_id:   # "Jane" at Acme -> the one Jane at Acme
            hits = [p for p in rows if p["company_id"] == company_id and norm(p["name"]).startswith(norm(first))]
            if len(hits) == 1:
                return hits[0]
        return None

    # -- the update
    def apply(self, data):
        comp_ids = {}
        for c in data.get("companies") or []:
            name = (c.get("name") or "").strip()
            if not name:
                continue
            cid = self.company_id(name)
            comp_ids[norm(name)] = cid
            row = self.conn.execute("SELECT * FROM companies WHERE id=?", (cid,)).fetchone()
            label_name = row["name"]
            if c.get("status") in db.STATUSES:
                self.set("companies", cid, "status", c["status"], "%s: status → %s" % (label_name, c["status"]))
            if c.get("response") in db.RESPONSES and c.get("response"):
                self.set("companies", cid, "response", c["response"], "%s: response → %s" % (label_name, c["response"]))
                # same convention as the rest of the CRM: rejected / dead-end companies go to the Closed
                if c["response"] in ("Rejected", "Dead end") and c.get("status") not in db.STATUSES:
                    self.set("companies", cid, "status", "Closed", "%s: status → Closed" % label_name)
            if c.get("next_step"):
                self.set("companies", cid, "next_step", c["next_step"], "%s: next step → %s" % (label_name, c["next_step"]))
            if valid_date(c.get("follow_up")):
                self.set("companies", cid, "follow_up", valid_date(c["follow_up"]),
                         "%s: follow-up date → %s" % (label_name, valid_date(c["follow_up"])))
            for f in ("sector", "location"):
                if c.get(f) and not row[f]:
                    self.set("companies", cid, f, c[f], "%s: %s → %s" % (label_name, f, c[f]))
            if c.get("roles") and c["roles"].lower() not in (row["roles"] or "").lower():
                self.set("companies", cid, "roles", "; ".join(x for x in (row["roles"], c["roles"]) if x),
                         "%s: added role %s" % (label_name, c["roles"]))
            if c.get("notes"):
                self.set("companies", cid, "notes", "\n".join(x for x in (row["notes"], c["notes"]) if x),
                         "%s: added note" % label_name)

        person_ids = {}
        for p in data.get("people") or []:
            name = (p.get("name") or "").strip()
            if not name:
                continue
            cid = comp_ids.get(norm(p.get("company"))) or self.company_id(p.get("company"))
            if p.get("company"):
                comp_ids[norm(p["company"])] = cid
            found = self.find_person(name, cid)
            if found:
                pid = found["id"]
                if found["archived"]:
                    self.set("people", pid, "archived", 0, "Un-archived %s" % found["name"])
                if cid and not found["company_id"]:
                    self.set("people", pid, "company_id", cid, "%s: linked to company" % found["name"])
                for f in ("role", "email", "phone", "linkedin", "how_known"):
                    if p.get(f) and not found[f]:
                        self.set("people", pid, f, p[f], "%s: %s → %s" % (found["name"], f.replace("_", " "), p[f]))
                if valid_date(p.get("follow_up")):
                    self.set("people", pid, "follow_up", valid_date(p["follow_up"]),
                             "%s: follow-up date → %s" % (found["name"], valid_date(p["follow_up"])))
                if p.get("notes"):
                    self.set("people", pid, "notes", "\n".join(x for x in (found["notes"], p["notes"]) if x),
                             "%s: added note" % found["name"])
            else:
                cname = ""
                if cid:
                    cname = self.conn.execute("SELECT name FROM companies WHERE id=?", (cid,)).fetchone()[0]
                pid = self.create("people", "Added new person: %s%s" % (name, (" (" + cname + ")") if cname else ""),
                                  name=name, company_id=cid, company_name=cname or (p.get("company") or ""),
                                  role=p.get("role", ""), email=p.get("email", ""), phone=p.get("phone", ""),
                                  linkedin=p.get("linkedin", ""), how_known=p.get("how_known") or "Quick Log",
                                  follow_up=valid_date(p.get("follow_up")), notes=p.get("notes", ""))
            person_ids[norm(name)] = pid

        for i in data.get("interactions") or []:
            summary = (i.get("summary") or "").strip()
            if not summary:
                continue
            pid = person_ids.get(norm(i.get("person")))
            if not pid and i.get("person"):
                f = self.find_person(i["person"])
                pid = f["id"] if f else None
            cid = comp_ids.get(norm(i.get("company"))) or self.company_id(i.get("company"), create=False)
            if pid and not cid:
                cid = self.conn.execute("SELECT company_id FROM people WHERE id=?", (pid,)).fetchone()[0]
            d = valid_date(i.get("date")) or date.today().isoformat()
            kind = i.get("kind") if i.get("kind") in db.INTERACTION_KINDS else "Note"
            who = self.conn.execute("SELECT name FROM people WHERE id=?", (pid,)).fetchone()[0] if pid else ""
            self.create("interactions", "Logged %s on %s%s: %s" % (kind.lower(), d, (" with " + who) if who else "", summary),
                        date=d, kind=kind, summary=summary, next_steps=(i.get("next_steps") or "").strip(),
                        direction=i.get("direction") if i.get("direction") in db.DIRECTIONS else "",
                        company_id=cid, person_id=pid)

        for t in data.get("todos") or []:
            title = (t.get("title") or "").strip()
            if not title:
                continue
            cid = comp_ids.get(norm(t.get("company"))) or self.company_id(t.get("company"), create=False)
            due = valid_date(t.get("due_date"))
            self.create("todos", "Added to-do: %s%s" % (title, (" (due %s)" % due) if due else ""),
                        title=title, due_date=due, company_id=cid)
        return self.changes


def quick_update(text):
    """Parse the note with Claude, apply it, and save it as an undoable Quick Log entry."""
    if not text.strip():
        raise QuickUpdateError("Type an update first.")
    conn = db.connect()
    try:
        raw = run_claude(build_prompt(conn, text))
        data = extract_json(raw)
        changes = Applier(conn).apply(data)
        cur = conn.execute("INSERT INTO quick_updates (text, summary, changes, created_at) VALUES (?,?,?,?)",
                           (text.strip(), data.get("summary", ""), json.dumps(changes), db.now()))
        conn.commit()
        return {"id": cur.lastrowid, "summary": data.get("summary", ""), "changes": [c["label"] for c in changes]}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def undo(qid):
    conn = db.connect()
    try:
        q = conn.execute("SELECT * FROM quick_updates WHERE id=?", (qid,)).fetchone()
        if not q:
            raise QuickUpdateError("That log entry wasn't found.")
        if q["status"] == "undone":
            raise QuickUpdateError("That update was already undone.")
        done, skipped = [], []
        for c in reversed(json.loads(q["changes"])):
            if c["op"] == "create":
                if c["table"] == "interactions":
                    db.update_field(conn, "interactions", c["id"], "undone", 1)
                else:
                    db.update_field(conn, c["table"], c["id"], "archived", 1)
                done.append("Undid: " + c["label"])
            elif c["op"] == "set":
                cur = conn.execute("SELECT %s FROM %s WHERE id=?" % (c["field"], c["table"]), (c["id"],)).fetchone()[0]
                if str(cur if cur is not None else "") == str(c["new"] if c["new"] is not None else ""):
                    db.update_field(conn, c["table"], c["id"], c["field"], c["old"])
                    done.append("Undid: " + c["label"])
                else:
                    skipped.append("Kept (you've edited it since): " + c["label"])
        conn.execute("UPDATE quick_updates SET status='undone', undone_at=? WHERE id=?", (db.now(), qid))
        conn.commit()
        return {"undone": done, "skipped": skipped}
    finally:
        conn.close()


def recent(limit=20):
    conn = db.connect()
    rows = [dict(r) for r in conn.execute("SELECT * FROM quick_updates ORDER BY id DESC LIMIT ?", (limit,))]
    conn.close()
    for r in rows:
        r["changes"] = [c["label"] for c in json.loads(r["changes"])]
    return rows
