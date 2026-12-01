"""Job Search CRM - a small web app that runs on your own computer.

Start it with start.command (Mac/Linux) or start.bat (Windows), then open http://127.0.0.1:5055
"""
import os
from datetime import date, timedelta

from flask import Flask, abort, jsonify, render_template, request

import db
import kpis
import quick_update as qu
import stale

app = Flask(__name__)

# Shared queries -------------------------------------------------------------------------------
REAL = "i.kind!='Imported' AND i.undone=0 AND i.deleted=0"   # interactions that count as contact

COMPANY_SQL = """
SELECT c.*,
  (SELECT GROUP_CONCAT(p.name, ', ') FROM people p WHERE p.company_id=c.id AND p.archived=0) AS contacts,
  (SELECT MAX(i.date) FROM interactions i WHERE %s
     AND (i.company_id=c.id OR i.person_id IN (SELECT id FROM people WHERE company_id=c.id))) AS last_contacted
FROM companies c
""" % REAL

PEOPLE_SQL = """
SELECT p.*, c.name AS linked_company,
  (SELECT MAX(i.date) FROM interactions i WHERE i.person_id=p.id AND %s) AS last_contacted
FROM people p LEFT JOIN companies c ON c.id=p.company_id
""" % REAL

TODO_SQL = """SELECT t.*, c.name AS company FROM todos t LEFT JOIN companies c ON c.id=t.company_id
              WHERE t.archived=0 AND t.done=%d
              ORDER BY CASE WHEN t.due_date='' THEN 1 ELSE 0 END, t.due_date, t.id"""


def q(conn, sql, args=()):
    return [dict(r) for r in conn.execute(sql, args).fetchall()]


def one(conn, sql, args=()):
    return conn.execute(sql, args).fetchone()[0]


def company_choices(conn):
    return q(conn, "SELECT id, name FROM companies WHERE archived=0 ORDER BY name COLLATE NOCASE")


def need(data, key):
    value = (data.get(key) or "").strip()
    if not value:
        raise ValueError("Please fill in the %s." % key.replace("_", " "))
    return value


@app.context_processor
def template_globals():
    return {"STATUSES": db.STATUSES, "RESPONSES": db.RESPONSES, "DIRECTIONS": db.DIRECTIONS,
            "TODO_CATEGORIES": db.TODO_CATEGORIES, "KINDS": db.INTERACTION_KINDS, "TODAY": db.today()}


# Pages ----------------------------------------------------------------------------------------
@app.route("/")
def dashboard():
    conn = db.connect()
    today = db.today()
    week = (date.today() + timedelta(days=7)).isoformat()
    open_stages = ",".join("'%s'" % s for s in ["To Research"] + db.ACTIVE_STATUSES)

    followups = [{"kind": "company", "id": c["id"], "name": c["name"], "date": c["follow_up"],
                  "what": c["next_step"] or "Follow up"}
                 for c in q(conn, "SELECT * FROM companies WHERE archived=0 AND follow_up!='' "
                                  "AND status IN (%s)" % open_stages)]
    followups += [{"kind": "person", "id": p["id"], "name": p["name"], "date": p["follow_up"], "what": "Follow up"}
                  for p in q(conn, "SELECT * FROM people WHERE archived=0 AND follow_up!=''")]
    followups.sort(key=lambda f: f["date"])
    overdue = [f for f in followups if f["date"] < today]
    upcoming = [f for f in followups if today <= f["date"] <= week]

    needs_fu, auto_closed, fu_days, _ = stale.run(conn)
    counts = dict(conn.execute("SELECT status, COUNT(*) FROM companies WHERE archived=0 GROUP BY status").fetchall())
    stats = {
        "applied": one(conn, "SELECT COUNT(*) FROM companies WHERE archived=0 AND (status IN ('Applied','Interviewing',"
                             "'Offer') OR date_applied!='' OR id IN (SELECT company_id FROM interactions "
                             "WHERE kind='Application' OR summary LIKE 'Applied:%'))"),
        "reached": one(conn, "SELECT COUNT(*) FROM companies WHERE archived=0 AND (response!='' "
                             "OR status IN ('Applied','Interviewing','Offer'))"),
        "waiting": one(conn, "SELECT COUNT(*) FROM companies WHERE archived=0 AND status!='Closed' "
                             "AND response='No reply yet'"),
        "talking": one(conn, "SELECT COUNT(*) FROM companies WHERE archived=0 AND status!='Closed' "
                             "AND response='In conversation'"),
        "rejected": one(conn, "SELECT COUNT(*) FROM companies WHERE archived=0 AND response='Rejected'"),
    }
    todos = q(conn, TODO_SQL % 0)
    recent = q(conn, """SELECT i.*, c.name AS company, p.name AS person FROM interactions i
                        LEFT JOIN companies c ON c.id=i.company_id LEFT JOIN people p ON p.id=i.person_id
                        WHERE %s ORDER BY i.date DESC, i.id DESC LIMIT 5""" % REAL)
    conn.close()
    return render_template("dashboard.html", overdue=overdue, followups=overdue + upcoming, todos=todos,
                           recent=recent, stats=stats, stage_counts={s: counts.get(s, 0) for s in db.STATUSES},
                           needs_fu=needs_fu, auto_closed=auto_closed, fu_days=fu_days)


@app.route("/quick")
def quick_page():
    return render_template("quick.html", recent=qu.recent(30))


@app.route("/pipeline")
def pipeline_page():
    conn = db.connect()
    pipeline = {s: [] for s in db.STATUSES}
    for c in q(conn, "SELECT * FROM companies WHERE archived=0 ORDER BY updated_at DESC"):
        pipeline.setdefault(c["status"], []).append(c)
    conn.close()
    return render_template("pipeline.html", pipeline=pipeline)


@app.route("/companies")
def companies():
    conn = db.connect()
    show_archived = request.args.get("archived") == "1"
    rows = q(conn, COMPANY_SQL + " WHERE c.archived=? ORDER BY c.name COLLATE NOCASE", (int(show_archived),))
    conn.close()
    return render_template("companies.html", rows=rows, show_archived=show_archived)


@app.route("/companies/<int:cid>")
def company_detail(cid):
    conn = db.connect()
    rows = q(conn, COMPANY_SQL + " WHERE c.id=?", (cid,))
    if not rows:
        abort(404)
    people = q(conn, PEOPLE_SQL + " WHERE p.company_id=? AND p.archived=0 ORDER BY p.name", (cid,))
    timeline = q(conn, """SELECT i.*, p.name AS person FROM interactions i LEFT JOIN people p ON p.id=i.person_id
                          WHERE i.company_id=? OR i.person_id IN (SELECT id FROM people WHERE company_id=?)
                          ORDER BY (i.kind='Imported'), i.date DESC, i.id DESC""", (cid, cid))
    history = q(conn, "SELECT * FROM history WHERE table_name='companies' AND row_id=? ORDER BY id DESC", (cid,))
    todos = q(conn, "SELECT * FROM todos WHERE company_id=? AND archived=0 ORDER BY done, due_date", (cid,))
    conn.close()
    return render_template("company.html", c=rows[0], people=people, timeline=timeline, history=history, todos=todos)


@app.route("/network")
def network():
    conn = db.connect()
    show_archived = request.args.get("archived") == "1"
    rows = q(conn, PEOPLE_SQL + " WHERE p.archived=? ORDER BY p.name COLLATE NOCASE", (int(show_archived),))
    companies_list = company_choices(conn)
    conn.close()
    return render_template("network.html", rows=rows, companies=companies_list, show_archived=show_archived)


@app.route("/network/<int:pid>")
def person_detail(pid):
    conn = db.connect()
    rows = q(conn, PEOPLE_SQL + " WHERE p.id=?", (pid,))
    if not rows:
        abort(404)
    timeline = q(conn, """SELECT i.*, c.name AS company FROM interactions i LEFT JOIN companies c ON c.id=i.company_id
                          WHERE i.person_id=? ORDER BY (i.kind='Imported'), i.date DESC, i.id DESC""", (pid,))
    history = q(conn, """SELECT * FROM history WHERE (table_name='people' AND row_id=?)
                           OR (table_name='interactions' AND field!='(created)'
                               AND row_id IN (SELECT id FROM interactions WHERE person_id=?))
                         ORDER BY id DESC""", (pid, pid))
    conn.close()
    return render_template("person.html", p=rows[0], timeline=timeline, history=history)


@app.route("/todos")
def todos():
    conn = db.connect()
    active = q(conn, TODO_SQL % 0)
    groups = {}
    for t in active:
        groups.setdefault(t["category"] if t["category"] in db.TODO_CATEGORIES else "Other", []).append(t)
    done = q(conn, TODO_SQL.replace("ORDER BY", "ORDER BY t.done_at DESC,") % 1)
    pending = one(conn, "SELECT COUNT(*) FROM companies WHERE archived=0 AND status='Applied'")
    companies_list = company_choices(conn)
    conn.close()
    return render_template("todos.html", groups=groups, done=done, companies=companies_list,
                           active_total=len(active), pending=pending)


@app.route("/pending")
def pending_page():
    conn = db.connect()
    rows = sorted(stale.stale_applied(conn), key=lambda r: -(r["days"] or 0))
    fu_days, close_days = int(db.get_setting(conn, "followup_days")), int(db.get_setting(conn, "autoclose_days"))
    conn.close()
    return render_template("pending.html", rows=rows, fu_days=fu_days, close_days=close_days)


@app.route("/activity")
def activity_page():
    conn = db.connect()
    rows = q(conn, """SELECT i.*, p.name AS person, c.name AS company FROM interactions i
                      LEFT JOIN people p ON p.id=i.person_id LEFT JOIN companies c ON c.id=i.company_id
                      WHERE %s ORDER BY i.date DESC, i.id DESC LIMIT 300""" % REAL)
    conn.close()
    return render_template("activity.html", rows=rows)


@app.route("/stats")
def stats_page():
    conn = db.connect()
    k = kpis.compute(conn)
    conn.close()
    return render_template("stats.html", k=k)


# API (used by the pages' JavaScript) ----------------------------------------------------------
@app.errorhandler(ValueError)
def bad_request(e):
    return jsonify(ok=False, error=str(e)), 400


@app.post("/api/<table>/<int:row_id>")
def api_update(table, row_id):
    data = request.get_json(force=True)
    value = data.get("value")
    if data.get("field") in ("company_id", "person_id") and value in ("", None):
        value = None
    conn = db.connect()
    try:
        changed = db.update_field(conn, table, row_id, data.get("field"), value)
        conn.commit()
    finally:
        conn.close()
    return jsonify(ok=True, changed=changed)


@app.post("/api/new/<table>")
def api_create(table):
    d = request.get_json(force=True)
    conn = db.connect()
    try:
        if table == "companies":
            rid = db.insert(conn, "companies", name=need(d, "name"), status=d.get("status") or "To Research",
                            sector=d.get("sector", ""), location=d.get("location", ""), roles=d.get("roles", ""))
        elif table == "people":
            rid = db.insert(conn, "people", name=need(d, "name"), company_id=d.get("company_id") or None,
                            company_name=d.get("company_name", ""), role=d.get("role", ""),
                            how_known=d.get("how_known", ""), email=d.get("email", ""),
                            phone=d.get("phone", ""), linkedin=d.get("linkedin", ""))
        elif table == "todos":
            rid = db.insert(conn, "todos", title=need(d, "title"), due_date=d.get("due_date", ""),
                            company_id=d.get("company_id") or None, person_id=d.get("person_id") or None,
                            category=d.get("category") if d.get("category") in db.TODO_CATEGORIES else "")
        elif table == "interactions":
            cid, pid = d.get("company_id") or None, d.get("person_id") or None
            if pid and not cid:          # logged against a person: also tie it to their company
                cid = one(conn, "SELECT company_id FROM people WHERE id=?", (pid,))
            steps = (d.get("next_steps") or "").strip()
            rid = db.insert(conn, "interactions", date=d.get("date") or db.today(), kind=d.get("kind") or "Note",
                            direction=d.get("direction") if d.get("direction") in db.DIRECTIONS else "",
                            summary=need(d, "summary"), next_steps=steps, company_id=cid, person_id=pid)
            if (d.get("follow_up") or "").strip() and (pid or cid):     # follow-up goes on the person, else company
                db.update_field(conn, "people" if pid else "companies", pid or cid, "follow_up", d["follow_up"])
            if steps and cid:            # the company's "Next step" shows the latest; older ones stay on each entry
                db.update_field(conn, "companies", cid, "next_step", steps)
        else:
            abort(404)
        conn.commit()
    finally:
        conn.close()
    return jsonify(ok=True, id=rid)


@app.post("/api/quick")
def api_quick():
    try:
        return jsonify(ok=True, **qu.quick_update((request.get_json(force=True) or {}).get("text", "")))
    except qu.NotSignedIn:
        return jsonify(ok=False, error="Claude Code isn't signed in yet. Run 'sign in to Claude' in your CRM "
                                       "folder (see the README), then try again."), 400
    except qu.QuickUpdateError as e:
        return jsonify(ok=False, error=str(e)), 400


@app.post("/api/quick/<int:qid>/undo")
def api_quick_undo(qid):
    try:
        return jsonify(ok=True, **qu.undo(qid))
    except qu.QuickUpdateError as e:
        return jsonify(ok=False, error=str(e)), 400


@app.post("/api/settings")
def api_settings():
    d = request.get_json(force=True)
    conn = db.connect()
    try:
        for key in ("followup_days", "autoclose_days"):
            if key in d:
                v = int(d[key]) if str(d[key]).strip().isdigit() else 0
                if not 1 <= v <= 365:
                    raise ValueError("Pick a number of days between 1 and 365.")
                db.set_setting(conn, key, v)
        conn.commit()
    finally:
        conn.close()
    return jsonify(ok=True)


@app.post("/api/backup")
def api_backup():
    return jsonify(ok=True, file=os.path.basename(db.backup("manual")))


db.init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5055))
    print("\n  Job Search CRM is running at  http://127.0.0.1:%d\n"
          "  Leave this window open while you use it. Press Ctrl+C (or close the window) to stop.\n" % port)
    app.run(host="127.0.0.1", port=port, debug=False)
