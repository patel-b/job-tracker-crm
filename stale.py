"""Stale "Applied" companies.

For each company in "Applied", the clock starts at the most recent of:
  * any logged interaction with the company or its people (yours or theirs; not imports, deleted or undone entries)
  * its "Date applied"
  * the day it was moved to "Applied" (from the change log)

  >= followup_days (default 14)  -> flagged on the Dashboard and the Pending page
  >= autoclose_days (default 30) -> moved to Closed / Response "Rejected" (logged; drag it back any time)

Never touched: companies "In conversation", or with a follow-up date today or later (you've planned something).
Auto-close runs at most once a day, the first time the Dashboard is opened. Both numbers are set on the Pending page.
"""
import json
from datetime import date

import db

ACTIVITY_SQL = """
SELECT c.id, c.name, c.roles, c.response, c.follow_up, c.date_applied, c.next_step,
  (SELECT MAX(i.date) FROM interactions i
     WHERE i.kind!='Imported' AND i.undone=0 AND i.deleted=0
       AND (i.company_id=c.id OR i.person_id IN (SELECT id FROM people WHERE company_id=c.id))) AS last_touch,
  (SELECT MAX(substr(h.changed_at,1,10)) FROM history h
     WHERE h.table_name='companies' AND h.row_id=c.id AND h.field='status' AND h.new_value='Applied') AS moved_to_applied,
  substr(c.created_at,1,10) AS created
FROM companies c WHERE c.archived=0 AND c.status='Applied'
"""


def _days(d, today):
    try:
        return (today - date.fromisoformat(d[:10])).days
    except (TypeError, ValueError):
        return None


def stale_applied(conn, today=None):
    today = today or date.today()
    out = []
    for r in conn.execute(ACTIVITY_SQL).fetchall():
        r = dict(r)
        # "Date applied" (if you filled it in) beats the day the card was moved to Applied
        start = r["date_applied"] or r["moved_to_applied"]
        candidates = [x for x in (r["last_touch"], start) if x]
        since = max(candidates) if candidates else r["created"]
        r["since"] = since
        r["days"] = _days(since, today)
        r["protected"] = (r["response"] == "In conversation") or bool(r["follow_up"] and r["follow_up"] >= today.isoformat())
        out.append(r)
    return out


def run(conn, today=None):
    """Returns (needs_follow_up, closed_today, followup_days, autoclose_days). Auto-closes at most once a day."""
    today = today or date.today()
    fu_days = int(db.get_setting(conn, "followup_days"))
    close_days = int(db.get_setting(conn, "autoclose_days"))
    rows = stale_applied(conn, today)

    closed = []
    already = conn.execute("SELECT value FROM meta WHERE key='autoclose_last_run'").fetchone()
    if not already or already[0] != today.isoformat():
        for r in rows:
            if r["days"] is not None and r["days"] >= close_days and not r["protected"]:
                db.update_field(conn, "companies", r["id"], "status", "Closed")
                db.update_field(conn, "companies", r["id"], "response", "Rejected")
                note = "Auto-closed on %s: no activity for %d days since %s (rule: %d days)" % (
                    today.isoformat(), r["days"], r["since"], close_days)
                cur = conn.execute("SELECT notes FROM companies WHERE id=?", (r["id"],)).fetchone()[0] or ""
                db.update_field(conn, "companies", r["id"], "notes", "\n".join(x for x in (cur, note) if x))
                closed.append(r)
        conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('autoclose_last_run', ?)", (today.isoformat(),))
        conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('autoclose_last_closed', ?)",
                     (json.dumps([{"id": r["id"], "name": r["name"]} for r in closed]),))
        conn.commit()
    else:                                    # already ran today: report what it closed then
        saved = conn.execute("SELECT value FROM meta WHERE key='autoclose_last_closed'").fetchone()
        try:
            closed = json.loads(saved[0]) if saved and saved[0] else []
        except ValueError:                   # older format: comma-separated names
            closed = [{"id": None, "name": n} for n in saved[0].split(", ")]

    closed_ids = {r["id"] for r in closed}
    needs = sorted([r for r in rows if r["id"] not in closed_ids and r["days"] is not None
                    and fu_days <= r["days"] < close_days and not r["protected"]],
                   key=lambda r: -r["days"])
    return needs, closed, fu_days, close_days
