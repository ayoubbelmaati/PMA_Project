"""Connexion SQLite partagée + création des tables."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "pma.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
    email TEXT PRIMARY KEY, first_name TEXT NOT NULL, last_name TEXT NOT NULL,
    password_hash TEXT NOT NULL, created REAL NOT NULL,
    failed_logins INTEGER NOT NULL DEFAULT 0, locked_until REAL NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS pending_signups(
    email TEXT PRIMARY KEY, first_name TEXT NOT NULL, last_name TEXT NOT NULL,
    password_hash TEXT NOT NULL, otp_hash TEXT NOT NULL, otp_salt TEXT NOT NULL,
    expires REAL NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, last_sent REAL NOT NULL);
CREATE TABLE IF NOT EXISTS conversations(
    id TEXT PRIMARY KEY, user TEXT NOT NULL, title TEXT NOT NULL,
    created REAL NOT NULL, updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS messages(
    id INTEGER PRIMARY KEY AUTOINCREMENT, conv_id TEXT NOT NULL,
    role TEXT NOT NULL, content TEXT NOT NULL,
    sources TEXT NOT NULL DEFAULT '[]', ts REAL NOT NULL);
CREATE INDEX IF NOT EXISTS idx_conv_user ON conversations(user, updated DESC);
CREATE INDEX IF NOT EXISTS idx_msg_conv ON messages(conv_id, id);
"""


@contextmanager
def db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init() -> None:
    with db() as c:
        c.executescript(SCHEMA)
