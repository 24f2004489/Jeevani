import sqlite3
from pathlib import Path
from uuid import uuid4

from app import db


def test_existing_observations_table_migrates_onset_column(monkeypatch):
    original_connection = db._con
    legacy_path = Path(__file__).with_name(f"legacy-{uuid4().hex}.db")
    monkeypatch.setattr(db, "DB_PATH", legacy_path)
    legacy = sqlite3.connect(db.DB_PATH)
    legacy.execute("""CREATE TABLE observations (
        id INTEGER PRIMARY KEY AUTOINCREMENT, patient_id INTEGER NOT NULL, call_id INTEGER,
        hpo TEXT NOT NULL, label TEXT NOT NULL, status TEXT NOT NULL, quote TEXT, quote_en TEXT,
        confidence REAL, source TEXT, ts REAL NOT NULL)""")
    legacy.close()
    db._con = None
    try:
        columns = {row["name"] for row in db.con().execute("PRAGMA table_info(observations)")}
        assert "onset" in columns
    finally:
        db._con.close()
        db._con = original_connection
        legacy_path.unlink(missing_ok=True)
