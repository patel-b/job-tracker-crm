"""Fill an EMPTY CRM with made-up example data, so you can see how everything works.

    Mac / Linux:  .venv/bin/python demo_data.py
    Windows:      .venv\\Scripts\\python demo_data.py

All companies and people below are fictional. It refuses to touch a CRM that already has data.
To start fresh afterwards: close the CRM, delete the file data/crm.db, and start it again.
"""
import sys
from datetime import date, timedelta

import db


def d(days_ago):
    return (date.today() - timedelta(days=days_ago)).isoformat()


COMPANIES = [  # name, status, response, sector, location, role, applied (days ago), follow-up (days from now)
    ("Northwind Health", "Interviewing", "In conversation", "Healthcare", "Toronto", "SDR", 21, 2),
    ("Brightpath Analytics", "Applied", "No reply yet", "SaaS", "Remote", "BDR", 16, None),
    ("Lumen Bio", "Applied", "No reply yet", "Biotech", "Boston", "Business Development Associate", 9, None),
    ("Cobalt Pay", "To Reach Out", "", "Fintech", "New York", "SDR", None, 1),
    ("Harbor Labs", "Offer", "In conversation", "AI", "Toronto", "GTM Associate", 34, None),
    ("Pinecrest Software", "Closed", "Rejected", "SaaS", "Chicago", "BDR", 40, None),
    ("Meridian Care", "To Research", "", "Healthcare", "Vancouver", "", None, None),
    ("Quill AI", "Applied", "No reply yet", "AI", "Remote", "Founding SDR", 4, None),
    ("Atlas Robotics", "To Research", "", "Robotics", "Montreal", "", None, None),
    ("Evergreen Logistics", "Closed", "Dead end", "Logistics", "Toronto", "SDR", 50, None),
]

PEOPLE = [  # name, company, role, how known
    ("Jordan Lee", "Northwind Health", "SDR Manager", "Cold email"),
    ("Priya Shah", "Northwind Health", "Recruiter", "Applied online"),
    ("Sam Carter", "Brightpath Analytics", "Head of Sales", "LinkedIn"),
    ("Alex Kim", "Harbor Labs", "Co-founder", "Friend of a friend"),
    ("Morgan Diaz", "Cobalt Pay", "Account Executive", "Alumni network"),
    ("Taylor Brooks", "Lumen Bio", "Talent Partner", "Career fair"),
]

INTERACTIONS = [  # days ago, kind, direction, person, summary, next steps
    (20, "Email", "out", "Jordan Lee", "Cold email about the SDR opening", ""),
    (18, "Email", "in", "Jordan Lee", "Replied - happy to chat", "Book a call"),
    (14, "Call", "both", "Jordan Lee", "20-min intro call about the team", "Send resume"),
    (6, "Interview", "both", "Priya Shah", "First-round interview", "Prep mock cold call"),
    (15, "LinkedIn", "out", "Sam Carter", "Connection note after applying", ""),
    (8, "Email", "out", "Sam Carter", "Follow-up email", ""),
    (30, "Coffee chat", "both", "Alex Kim", "Coffee chat about the GTM role", "Apply"),
    (3, "Call", "in", "Alex Kim", "Offer call!", "Review offer details"),
    (5, "LinkedIn", "out", "Morgan Diaz", "Asked about the team", ""),
    (7, "Call", "out", "Taylor Brooks", "Left a voicemail", ""),
    (6, "Email", "out", "Taylor Brooks", "Follow-up email", ""),
]

TODOS = [  # title, due (days from now), company
    ("Prep for Northwind Health interview", 2, "Northwind Health"),
    ("Follow up with Sam at Brightpath", 1, "Brightpath Analytics"),
    ("Research Meridian Care's sales team", 5, "Meridian Care"),
    ("Review Harbor Labs offer", 0, "Harbor Labs"),
    ("Update resume with latest project", None, None),
]


def main():
    db.init_db()
    conn = db.connect()
    if conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0]:
        sys.exit("Your CRM already has data, so the demo wasn't loaded. (Delete data/crm.db first if you want a fresh start.)")
    ids, pids = {}, {}
    for name, status, response, sector, loc, role, applied, fu in COMPANIES:
        ids[name] = db.insert(conn, "companies", name=name, status=status, response=response, sector=sector,
                              location=loc, roles=role, date_applied=d(applied) if applied else "",
                              follow_up=d(-fu) if fu is not None else "")
    for name, company, role, how in PEOPLE:
        pids[name] = db.insert(conn, "people", name=name, company_id=ids[company], company_name=company,
                               role=role, how_known=how)
    for ago, kind, direction, person, summary, steps in INTERACTIONS:
        cid = conn.execute("SELECT company_id FROM people WHERE id=?", (pids[person],)).fetchone()[0]
        db.insert(conn, "interactions", date=d(ago), kind=kind, direction=direction, summary=summary,
                  next_steps=steps, person_id=pids[person], company_id=cid)
    for title, due, company in TODOS:
        db.insert(conn, "todos", title=title, due_date=d(-due) if due is not None else "",
                  company_id=ids.get(company))
    conn.commit()
    conn.close()
    print("Loaded %d example companies, %d people, %d interactions and %d to-dos. Open the CRM to explore."
          % (len(COMPANIES), len(PEOPLE), len(INTERACTIONS), len(TODOS)))


if __name__ == "__main__":
    main()
