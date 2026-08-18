"""SQLite: jobs transitorios (se limpian) + log de consentimiento (permanente).

Privacidad: la foto y el video generado viven en Spaces con TTL corto y se
borran. Lo ÚNICO permanente es el log de consentimiento: IP, timestamp, hash
de la foto y video elegido — sin la foto en sí. Es la evidencia legal de que
el usuario declaró que la foto era suya.
"""
import sqlite3
import time
from contextlib import contextmanager

from app import config

_SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    status TEXT NOT NULL,           -- queued | processing | done | error
    error TEXT,
    video_id TEXT NOT NULL,
    duration INTEGER NOT NULL,
    photo_key TEXT NOT NULL,
    output_key TEXT,
    created_at REAL NOT NULL,
    finished_at REAL
);
CREATE TABLE IF NOT EXISTS consent_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    ip TEXT NOT NULL,
    user_agent TEXT,
    photo_sha256 TEXT NOT NULL,
    video_id TEXT NOT NULL,
    duration INTEGER NOT NULL,
    declared_ownership INTEGER NOT NULL
);
"""


@contextmanager
def conn():
    c = sqlite3.connect(config.DATABASE_PATH)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    finally:
        c.close()


def init():
    with conn() as c:
        c.executescript(_SCHEMA)


def log_consent(ip: str, user_agent: str, photo_sha256: str, video_id: str, duration: int):
    with conn() as c:
        c.execute(
            "INSERT INTO consent_log (ts, ip, user_agent, photo_sha256, video_id, duration, declared_ownership)"
            " VALUES (?, ?, ?, ?, ?, ?, 1)",
            (time.time(), ip, user_agent, photo_sha256, video_id, duration),
        )


def create_job(job_id: str, video_id: str, duration: int, photo_key: str):
    with conn() as c:
        c.execute(
            "INSERT INTO jobs (id, status, video_id, duration, photo_key, created_at)"
            " VALUES (?, 'queued', ?, ?, ?, ?)",
            (job_id, video_id, duration, photo_key, time.time()),
        )


def update_job(job_id: str, **fields):
    sets = ", ".join(f"{k} = ?" for k in fields)
    with conn() as c:
        c.execute(f"UPDATE jobs SET {sets} WHERE id = ?", (*fields.values(), job_id))


def get_job(job_id: str):
    with conn() as c:
        row = c.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return dict(row) if row else None


def expired_jobs(now: float):
    """Jobs cuyos archivos ya deben borrarse (por TTL)."""
    upload_deadline = now - config.UPLOAD_TTL_MINUTES * 60
    output_deadline = now - config.OUTPUT_TTL_MINUTES * 60
    with conn() as c:
        rows = c.execute(
            "SELECT * FROM jobs WHERE created_at < ? OR (finished_at IS NOT NULL AND finished_at < ?)",
            (upload_deadline, output_deadline),
        ).fetchall()
        return [dict(r) for r in rows]


def delete_job(job_id: str):
    with conn() as c:
        c.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
