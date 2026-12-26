"""SQLite acts as the single writer for this local simulation."""
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS requests(
  user TEXT, key TEXT, payload TEXT, response TEXT, status INTEGER,
  PRIMARY KEY(user,key)
);
CREATE TABLE IF NOT EXISTS offers(
  id TEXT PRIMARY KEY, user TEXT, kind TEXT, terms TEXT, expires TEXT, result TEXT
);
CREATE TABLE IF NOT EXISTS plans(
  id TEXT PRIMARY KEY, user TEXT, amount TEXT, frequency TEXT, anchor INTEGER,
  due TEXT, state TEXT CHECK(state IN ('active','paused','cancelled'))
);
CREATE INDEX IF NOT EXISTS active_due ON plans(state,due);
CREATE TABLE IF NOT EXISTS ledger(
  id TEXT PRIMARY KEY, user TEXT, plan TEXT, due TEXT, at TEXT, details TEXT,
  UNIQUE(plan,due)
);
CREATE TABLE IF NOT EXISTS events(
  seq INTEGER PRIMARY KEY, user TEXT, at TEXT, event TEXT, details TEXT
);
CREATE INDEX IF NOT EXISTS user_events ON events(user,seq);
"""


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.write() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def write(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        finally:
            db.close()

    def rows(self, table, user):
        if table not in ("ledger", "plans", "events"):
            raise ValueError("Unknown table")
        with self.write() as db:
            rows = db.execute(f"SELECT * FROM {table} WHERE user=? ORDER BY rowid", (user,))
            return [unpack(row) for row in rows]


def unpack(row):
    data = dict(row)
    if "details" in data:
        data["details"] = json.loads(data["details"])
    return data


def record(db, user, timestamp, event, **details):
    db.execute("INSERT INTO events(user,at,event,details) VALUES(?,?,?,?)",
               (user, timestamp.isoformat(), event, encode(details)))
