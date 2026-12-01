"""Log a LinkedIn outreach message in the Job Search CRM.

Used by the linkedin-job-outreach skill. Works whether or not the CRM app is running.
Never deletes or overwrites history: new rows are added and every field change is
written to the CRM's change log.

    python3 .claude/skills/linkedin-job-outreach/log_outreach.py \
        --person "Jane Doe" --company "Acme Health" --role "BDR" \
        --message "Hi Jane! ..." [--linkedin URL] [--job-link URL] [--applied] [--date YYYY-MM-DD]
"""
import argparse
import os
import sys
from datetime import date, timedelta

CRM_DIR = os.environ.get("CRM_DIR") or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, CRM_DIR)
import db  # noqa: E402  (the CRM's own database helpers)

EARLY = ("To Research", "To Reach Out", "Closed")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--person", required=True)
    ap.add_argument("--company", required=True)
    ap.add_argument("--role", required=True)
    ap.add_argument("--message", required=True)
    ap.add_argument("--linkedin", default="")
    ap.add_argument("--job-link", default="")
    ap.add_argument("--applied", action="store_true", help="I've applied: move company to Applied")
    ap.add_argument("--date", default=date.today().isoformat())
    a = ap.parse_args()

    if not os.path.exists(db.DB_PATH):
        sys.exit("Can't find the CRM database at %s" % db.DB_PATH)
    follow_up = (date.fromisoformat(a.date) + timedelta(days=7)).isoformat()
    conn = db.connect()
    notes = []

    # ---- company: find (case-insensitive) or create
    c = conn.execute("SELECT * FROM companies WHERE lower(trim(name))=lower(trim(?)) ORDER BY archived, id LIMIT 1",
                     (a.company,)).fetchone()
    if c:
        cid = c["id"]
        if c["archived"]:
            db.update_field(conn, "companies", cid, "archived", 0)
            notes.append("un-archived company")
        if a.role.lower() not in (c["roles"] or "").lower():
            db.update_field(conn, "companies", cid, "roles", "; ".join(x for x in (c["roles"], a.role) if x))
        if a.job_link and not c["job_link"]:
            db.update_field(conn, "companies", cid, "job_link", a.job_link)
        if a.applied and c["status"] in EARLY:
            db.update_field(conn, "companies", cid, "status", "Applied")
            notes.append("status %s → Applied" % c["status"])
        if a.applied and not c["date_applied"]:
            db.update_field(conn, "companies", cid, "date_applied", a.date)
    else:
        cid = db.insert(conn, "companies", name=a.company.strip(), roles=a.role, job_link=a.job_link,
                        status="Applied" if a.applied else "To Reach Out",
                        date_applied=a.date if a.applied else "")
        notes.append("new company added")

    # ---- person: match on LinkedIn URL, else name at this company, else name anywhere
    p = None
    if a.linkedin:
        p = conn.execute("SELECT * FROM people WHERE linkedin!='' AND rtrim(linkedin,'/')=rtrim(?,'/')",
                         (a.linkedin,)).fetchone()
    if not p:
        p = conn.execute("SELECT * FROM people WHERE lower(name)=lower(?) AND company_id=?",
                         (a.person.strip(), cid)).fetchone()
    if not p:
        p = conn.execute("SELECT * FROM people WHERE lower(name)=lower(?) AND company_id IS NULL",
                         (a.person.strip(),)).fetchone()
    if p:
        pid = p["id"]
        if p["company_id"] is None:
            db.update_field(conn, "people", pid, "company_id", cid)
        if a.linkedin and not p["linkedin"]:
            db.update_field(conn, "people", pid, "linkedin", a.linkedin)
        if p["archived"]:
            db.update_field(conn, "people", pid, "archived", 0)
    else:
        pid = db.insert(conn, "people", name=a.person.strip(), company_id=cid, company_name=a.company.strip(),
                        how_known="LinkedIn outreach", linkedin=a.linkedin)
        notes.append("new person added")

    # ---- the interaction itself (its own dated entry) + follow-up
    db.insert(conn, "interactions", date=a.date, kind="LinkedIn", direction="out", company_id=cid, person_id=pid,
              summary="LinkedIn message re: %s role (%d chars):\n%s" % (a.role, len(a.message), a.message))
    db.update_field(conn, "people", pid, "follow_up", follow_up)
    conn.commit()
    conn.close()

    print("Logged in CRM: LinkedIn message to %s @ %s (%s) on %s. Follow-up set for %s.%s"
          % (a.person, a.company, a.role, a.date, follow_up, (" [" + "; ".join(notes) + "]") if notes else ""))
    print("Person page: http://127.0.0.1:5055/network/%d" % pid)


if __name__ == "__main__":
    main()
