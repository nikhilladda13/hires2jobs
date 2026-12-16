"""SQLite storage. Small JSON-document tables keep the MVP simple;
swap for Postgres + pgvector when moving to many users."""
import json
import os
import sqlite3
from contextlib import contextmanager

DB_PATH = os.environ.get("H2J_DB", os.path.join(os.path.dirname(__file__), "..", "hires2jobs.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS profile (id INTEGER PRIMARY KEY CHECK (id = 1), data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY, source TEXT, data TEXT NOT NULL, fetched_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS applications (
    job_id TEXT PRIMARY KEY, status TEXT NOT NULL, notes TEXT DEFAULT '',
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS answers (
    key TEXT PRIMARY KEY, question TEXT NOT NULL, answer TEXT DEFAULT '', category TEXT DEFAULT 'custom',
    approved INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS job_ai (
    job_id TEXT NOT NULL, kind TEXT NOT NULL, data TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (job_id, kind));
CREATE TABLE IF NOT EXISTS tailored (
    job_id TEXT PRIMARY KEY, data TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
"""


@contextmanager
def conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    finally:
        c.close()


def init():
    with conn() as c:
        c.executescript(SCHEMA)


def get_profile() -> dict:
    with conn() as c:
        r = c.execute("SELECT data FROM profile WHERE id = 1").fetchone()
    return json.loads(r["data"]) if r else {}


def save_profile(p: dict):
    with conn() as c:
        c.execute("INSERT INTO profile (id, data) VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET data = excluded.data",
                  (json.dumps(p),))


def upsert_jobs(jobs: list[dict]):
    with conn() as c:
        c.executemany(
            "INSERT INTO jobs (id, source, data) VALUES (?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET data = excluded.data, fetched_at = CURRENT_TIMESTAMP",
            [(j["id"], j.get("source", ""), json.dumps(j)) for j in jobs])


def all_jobs() -> list[dict]:
    with conn() as c:
        return [json.loads(r["data"]) for r in c.execute("SELECT data FROM jobs")]


def get_job(job_id: str) -> dict | None:
    with conn() as c:
        r = c.execute("SELECT data FROM jobs WHERE id = ?", (job_id,)).fetchone()
    return json.loads(r["data"]) if r else None


def applications() -> dict[str, dict]:
    with conn() as c:
        return {r["job_id"]: dict(r) for r in c.execute("SELECT * FROM applications")}


def set_application(job_id: str, status: str, notes: str = ""):
    with conn() as c:
        c.execute("INSERT INTO applications (job_id, status, notes) VALUES (?, ?, ?) "
                  "ON CONFLICT(job_id) DO UPDATE SET status = excluded.status, notes = excluded.notes, "
                  "updated_at = CURRENT_TIMESTAMP", (job_id, status, notes))


def answers() -> list[dict]:
    with conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM answers ORDER BY category, key")]


def upsert_answer(key: str, question: str, answer: str, category: str, approved: bool = True):
    with conn() as c:
        c.execute("INSERT INTO answers (key, question, answer, category, approved) VALUES (?, ?, ?, ?, ?) "
                  "ON CONFLICT(key) DO UPDATE SET question = excluded.question, answer = excluded.answer, "
                  "category = excluded.category, approved = excluded.approved",
                  (key, question, answer, category, int(approved)))


def delete_answer(key: str):
    with conn() as c:
        c.execute("DELETE FROM answers WHERE key = ?", (key,))


def save_tailored(job_id: str, data: dict):
    with conn() as c:
        c.execute("INSERT INTO tailored (job_id, data) VALUES (?, ?) "
                  "ON CONFLICT(job_id) DO UPDATE SET data = excluded.data, created_at = CURRENT_TIMESTAMP",
                  (job_id, json.dumps(data)))


def get_tailored(job_id: str) -> dict | None:
    with conn() as c:
        r = c.execute("SELECT data FROM tailored WHERE job_id = ?", (job_id,)).fetchone()
    return json.loads(r["data"]) if r else None


def save_job_ai(job_id: str, kind: str, data: dict):
    with conn() as c:
        c.execute("INSERT INTO job_ai (job_id, kind, data) VALUES (?, ?, ?) ON CONFLICT(job_id, kind) "
                  "DO UPDATE SET data = excluded.data, created_at = CURRENT_TIMESTAMP", (job_id, kind, json.dumps(data)))


def get_job_ai(job_id: str, kind: str) -> dict | None:
    with conn() as c:
        r = c.execute("SELECT data FROM job_ai WHERE job_id = ? AND kind = ?", (job_id, kind)).fetchone()
    return json.loads(r["data"]) if r else None
