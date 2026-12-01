"""Database setup and helpers.

Everything lives in one SQLite file: data/crm.db (created automatically, empty, on first run).

Nothing is ever really deleted:
  * every edit is written to the `history` table (old value -> new value)
  * every interaction (email, call, coffee chat...) is its own dated row
  * "delete", "archive" and "undo" only hide things; they can always be brought back
"""
import os
import sqlite3
from datetime import date, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")
BACKUP_DIR = os.path.join(HERE, "backups")
DB_PATH = os.path.join(DATA_DIR, "crm.db")

# ---------------------------------------------------------------- the vocabulary of the app
# Pipeline stages. "Closed" = rejected, dead end, or never replied (the Response says which).
STATUSES = ["To Research", "To Reach Out", "Applied", "Interviewing", "Offer", "Closed"]
ACTIVE_STATUSES = ["To Reach Out", "Applied", "Interviewing", "Offer"]
# How the company has responded so far (separate from the stage).
RESPONSES = ["", "No reply yet", "In conversation", "Rejected", "Dead end"]
INTERACTION_KINDS = ["Email", "Call", "Voicemail", "LinkedIn", "Text", "Coffee chat",
                     "Interview", "Application", "Meeting", "Note"]
# out = I reached out, in = they replied / reached out, both = a meeting or call that happened
DIRECTIONS = {"out": "I reached out", "in": "They replied / reached out", "both": "Meeting / call held"}
TODO_CATEGORIES = ["Meeting & Interview Prep", "Emails & Follow-ups", "Research", "Other"]
SETTING_DEFAULTS = {"followup_days": "14", "autoclose_days": "30"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS companies (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'To Research',
    response TEXT DEFAULT '',
    sector TEXT DEFAULT '',
    location TEXT DEFAULT '',
    roles TEXT DEFAULT '',
    job_link TEXT DEFAULT '',
    source TEXT DEFAULT '',
    date_applied TEXT DEFAULT '',
    next_step TEXT DEFAULT '',
    follow_up TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    archived INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS people (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    company_id INTEGER REFERENCES companies(id),
    company_name TEXT DEFAULT '',
    role TEXT DEFAULT '',
    how_known TEXT DEFAULT '',
    email TEXT DEFAULT '',
    phone TEXT DEFAULT '',
    linkedin TEXT DEFAULT '',
    follow_up TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    archived INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS interactions (
    id INTEGER PRIMARY KEY,
    date TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'Note',
    direction TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    next_steps TEXT NOT NULL DEFAULT '',
    company_id INTEGER REFERENCES companies(id),
    person_id INTEGER REFERENCES people(id),
    undone INTEGER NOT NULL DEFAULT 0,
    deleted INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS todos (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT '',
    due_date TEXT DEFAULT '',
    company_id INTEGER REFERENCES companies(id),
    person_id INTEGER REFERENCES people(id),
    done INTEGER NOT NULL DEFAULT 0,
    done_at TEXT DEFAULT '',
    archived INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY,
    table_name TEXT NOT NULL,
    row_id INTEGER NOT NULL,
    field TEXT NOT NULL,
    old_value TEXT,
    new_value TEXT,
    changed_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS quick_updates (
    id INTEGER PRIMARY KEY,
    text TEXT NOT NULL,
    summary TEXT DEFAULT '',
    changes TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'applied',
    created_at TEXT NOT NULL,
    undone_at TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
"""

# Columns added after the first version. Older databases get them on startup.
MIGRATIONS = [
    ("companies", "response", "TEXT DEFAULT ''"),
    ("interactions", "direction", "TEXT NOT NULL DEFAULT ''"),
    ("interactions", "next_steps", "TEXT NOT NULL DEFAULT ''"),
    ("interactions", "undone", "INTEGER NOT NULL DEFAULT 0"),
    ("interactions", "deleted", "INTEGER NOT NULL DEFAULT 0"),
    ("todos", "category", "TEXT NOT NULL DEFAULT ''"),
]

# The fields the web page is allowed to change, per table (also guards every UPDATE below).
EDITABLE = {
    "companies": {"name", "status", "response", "sector", "location", "roles", "job_link", "source",
                  "date_applied", "next_step", "follow_up", "notes", "archived"},
    "people": {"name", "company_id", "company_name", "role", "how_known", "email", "phone",
               "linkedin", "follow_up", "notes", "archived"},
    "todos": {"title", "category", "due_date", "company_id", "person_id", "done", "archived"},
    "interactions": {"date", "kind", "direction", "summary", "next_steps", "undone", "deleted"},
}


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today():
    return date.today().isoformat()


def connect():
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create the database if it doesn't exist and bring an older one up to date."""
    conn = connect()
    conn.executescript(SCHEMA)
    for table, col, decl in MIGRATIONS:
        if col not in {r[1] for r in conn.execute("PRAGMA table_info(%s)" % table)}:
            conn.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, col, decl))
            if (table, col) == ("todos", "category"):        # sort existing to-dos into columns
                for r in conn.execute("SELECT id, title FROM todos").fetchall():
                    conn.execute("UPDATE todos SET category=? WHERE id=?", (categorize(r[1]), r[0]))
    # The "Parking Lot" stage was renamed "Closed"
    for r in conn.execute("SELECT id FROM companies WHERE status='Parking Lot'").fetchall():
        conn.execute("UPDATE companies SET status='Closed' WHERE id=?", (r[0],))
        _log(conn, "companies", r[0], "status", "Parking Lot", "Closed")
    conn.commit()
    conn.close()


def backup(label="manual"):
    """Copy the database into backups/ with a timestamp (safe while the app is running)."""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    if not os.path.exists(DB_PATH):
        init_db()
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    dest = os.path.join(BACKUP_DIR, "crm_%s_%s.db" % (stamp, label))
    src, dst = sqlite3.connect(DB_PATH), sqlite3.connect(dest)
    with dst:
        src.backup(dst)
    src.close()
    dst.close()
    return dest


def _log(conn, table, row_id, field, old, new):
    conn.execute("INSERT INTO history (table_name, row_id, field, old_value, new_value, changed_at)"
                 " VALUES (?,?,?,?,?,?)", (table, row_id, field, old, new, now()))


def update_field(conn, table, row_id, field, value):
    """Change one field and record old -> new in history. Returns False if nothing changed."""
    if field not in EDITABLE.get(table, set()):
        raise ValueError("Field not editable: %s.%s" % (table, field))
    row = conn.execute("SELECT %s FROM %s WHERE id=?" % (field, table), (row_id,)).fetchone()
    if row is None:
        raise ValueError("Not found")
    old = row[0]
    if value is not None and not isinstance(value, (int, float)):
        value = str(value).strip()
    if str(old if old is not None else "") == str(value if value is not None else ""):
        return False
    if table == "interactions":                       # interactions have no updated_at
        conn.execute("UPDATE interactions SET %s=? WHERE id=?" % field, (value, row_id))
    elif table == "todos" and field == "done":
        conn.execute("UPDATE todos SET done=?, done_at=?, updated_at=? WHERE id=?",
                     (value, now() if str(value) == "1" else "", now(), row_id))
    else:
        conn.execute("UPDATE %s SET %s=?, updated_at=? WHERE id=?" % (table, field), (value, now(), row_id))
    _log(conn, table, row_id, field, old, value)
    return True


def insert(conn, table, **fields):
    """Add a row (and a "(created)" line in history). Returns the new id."""
    fields.setdefault("created_at", now())
    if table != "interactions":
        fields.setdefault("updated_at", now())
    if table == "todos" and not fields.get("category"):
        fields["category"] = categorize(fields.get("title"))
    cur = conn.execute("INSERT INTO %s (%s) VALUES (%s)" % (table, ", ".join(fields), ", ".join("?" * len(fields))),
                       tuple(fields.values()))
    _log(conn, table, cur.lastrowid, "(created)", None,
         fields.get("name") or fields.get("title") or fields.get("summary"))
    return cur.lastrowid


def categorize(title):
    """Pick a To-Dos column from the wording of a task."""
    t = " " + (title or "").lower().strip() + " "
    if t.lstrip().startswith(("research", "find ", "look into", "look at", "explore", "list ", "compare")):
        return "Research"
    if any(w in t for w in ("prep", "interview", "mock", "meeting", "coffee", "practice", "continue with", "rehearse")):
        return "Meeting & Interview Prep"
    if any(w in t for w in ("follow up", "follow-up", "email", "send", "message", " ask ", "reach out", "call ",
                            "check in", "text ", "linkedin", "referral", "thank", "reply", "dm ")):
        return "Emails & Follow-ups"
    if any(w in t for w in (" research", " find ", " look ")):
        return "Research"
    return "Other"


def get_setting(conn, key):
    r = conn.execute("SELECT value FROM meta WHERE key=?", ("setting:" + key,)).fetchone()
    return r[0] if r else SETTING_DEFAULTS.get(key, "")


def set_setting(conn, key, value):
    conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", ("setting:" + key, str(value)))
