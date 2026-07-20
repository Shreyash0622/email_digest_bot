"""
SQLite persistence: stores processed emails and a run-by-run execution
history (so status/health can be inspected later, same idea as the
'execution history' feature in the original scheduler challenge).
"""

import sqlite3
import time
from contextlib import contextmanager

import config


@contextmanager
def _connect():
    conn = sqlite3.connect(config.DB_PATH)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with _connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS emails (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER,
                account TEXT,
                subject TEXT,
                summary TEXT,
                category TEXT,
                created_at REAL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                started_at REAL,
                duration_seconds REAL,
                accounts_ok INTEGER,
                accounts_failed INTEGER,
                emails_processed INTEGER,
                emails_failed INTEGER
            )
        """)


def start_run() -> int:
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO runs (started_at, duration_seconds, accounts_ok, accounts_failed, emails_processed, emails_failed) VALUES (?, 0, 0, 0, 0, 0)",
            (time.time(),),
        )
        return cur.lastrowid


def finish_run(run_id: int, duration: float, accounts_ok: int, accounts_failed: int,
                emails_processed: int, emails_failed: int):
    with _connect() as conn:
        conn.execute(
            """UPDATE runs SET duration_seconds=?, accounts_ok=?, accounts_failed=?,
               emails_processed=?, emails_failed=? WHERE id=?""",
            (duration, accounts_ok, accounts_failed, emails_processed, emails_failed, run_id),
        )


def save_emails(run_id: int, processed_emails):
    with _connect() as conn:
        conn.executemany(
            "INSERT INTO emails (run_id, account, subject, summary, category, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            [
                (run_id, e.account, e.subject, e.summary, e.category, time.time())
                for e in processed_emails
            ],
        )


def get_recent_runs(limit: int = 10):
    with _connect() as conn:
        cur = conn.execute(
            "SELECT id, started_at, duration_seconds, accounts_ok, accounts_failed, emails_processed, emails_failed "
            "FROM runs ORDER BY id DESC LIMIT ?",
            (limit,),
        )
        return cur.fetchall()
