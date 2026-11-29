"""SQLite persistence. Every completed turn is saved immediately (call-drop safe)."""
from __future__ import annotations

import json
import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(os.getenv("JEEVANI_DB", Path(__file__).parent / "data" / "jeevani.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS patients (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL, age TEXT, sex TEXT, language TEXT NOT NULL,
  phone TEXT, caregiver TEXT, clinic TEXT, notes TEXT,
  created REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS calls (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  patient_id INTEGER NOT NULL REFERENCES patients(id),
  channel TEXT NOT NULL DEFAULT 'browser', language TEXT,
  started REAL NOT NULL, ended REAL, status TEXT NOT NULL DEFAULT 'active',
  state TEXT
);
CREATE TABLE IF NOT EXISTS turns (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  call_id INTEGER NOT NULL REFERENCES calls(id),
  role TEXT NOT NULL, text TEXT, text_en TEXT, meta TEXT, ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS observations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  patient_id INTEGER NOT NULL REFERENCES patients(id),
  call_id INTEGER, hpo TEXT NOT NULL, label TEXT NOT NULL,
  status TEXT NOT NULL,             -- present | absent
  quote TEXT, quote_en TEXT, confidence REAL, source TEXT,
  onset TEXT, ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS labs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  patient_id INTEGER NOT NULL, call_id INTEGER,
  test TEXT, value TEXT, unit TEXT, quote TEXT, needs_verification INTEGER DEFAULT 1,
  ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS flags (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  patient_id INTEGER NOT NULL, call_id INTEGER,
  kind TEXT NOT NULL, detail TEXT, ts REAL NOT NULL, resolved INTEGER DEFAULT 0
);
"""


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    return con


_con: sqlite3.Connection | None = None


def con() -> sqlite3.Connection:
    global _con
    if _con is None:
        _con = connect()
        _con.executescript(SCHEMA)
        columns = {row["name"] for row in _con.execute("PRAGMA table_info(observations)")}
        if "onset" not in columns:
            _con.execute("ALTER TABLE observations ADD COLUMN onset TEXT")
            _con.commit()
    return _con


@contextmanager
def tx():
    c = con()
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise


def rows(sql: str, *args) -> list[dict]:
    return [dict(r) for r in con().execute(sql, args).fetchall()]


def one(sql: str, *args) -> dict | None:
    r = con().execute(sql, args).fetchone()
    return dict(r) if r else None


def insert(table: str, **values) -> int:
    values.setdefault("ts", time.time()) if table in {"turns", "observations", "labs", "flags"} else None
    keys = ", ".join(values)
    qs = ", ".join("?" for _ in values)
    with tx() as c:
        cur = c.execute(f"INSERT INTO {table} ({keys}) VALUES ({qs})",
                        [json.dumps(v) if isinstance(v, (dict, list)) else v for v in values.values()])
        return int(cur.lastrowid)


def update(table: str, row_id: int, **values) -> None:
    sets = ", ".join(f"{k}=?" for k in values)
    with tx() as c:
        c.execute(f"UPDATE {table} SET {sets} WHERE id=?",
                  [json.dumps(v) if isinstance(v, (dict, list)) else v for v in values.values()] + [row_id])
