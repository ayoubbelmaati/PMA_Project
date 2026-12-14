"""Comptes utilisateurs et inscriptions en attente de confirmation (OTP)."""
import sqlite3
import time

from database.core import db


# ---------- Utilisateurs ----------
def get_user(email: str) -> dict | None:
    with db() as c:
        row = c.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    return dict(row) if row else None


def create_user(email: str, first_name: str, last_name: str, password_hash: str) -> bool:
    """False si le compte existe déjà."""
    try:
        with db() as c:
            c.execute("INSERT INTO users(email, first_name, last_name, password_hash, created) "
                      "VALUES (?,?,?,?,?)", (email, first_name, last_name, password_hash, time.time()))
        return True
    except sqlite3.IntegrityError:
        return False


def register_failure(email: str, max_failed: int, lock_seconds: int) -> None:
    with db() as c:
        c.execute("UPDATE users SET failed_logins = failed_logins + 1 WHERE email=?", (email,))
        c.execute("UPDATE users SET locked_until=?, failed_logins=0 "
                  "WHERE email=? AND failed_logins >= ?",
                  (time.time() + lock_seconds, email, max_failed))


def reset_failures(email: str) -> None:
    with db() as c:
        c.execute("UPDATE users SET failed_logins=0, locked_until=0 WHERE email=?", (email,))


# ---------- Inscriptions en attente ----------
def save_pending(email, first_name, last_name, password_hash, otp_hash, otp_salt, expires) -> None:
    with db() as c:
        c.execute("INSERT OR REPLACE INTO pending_signups"
                  "(email, first_name, last_name, password_hash, otp_hash, otp_salt, expires, attempts, last_sent) "
                  "VALUES (?,?,?,?,?,?,?,0,?)",
                  (email, first_name, last_name, password_hash, otp_hash, otp_salt, expires, time.time()))


def get_pending(email: str) -> dict | None:
    with db() as c:
        row = c.execute("SELECT * FROM pending_signups WHERE email=?", (email,)).fetchone()
    return dict(row) if row else None


def update_pending_otp(email: str, otp_hash: str, otp_salt: str, expires: float) -> None:
    with db() as c:
        c.execute("UPDATE pending_signups SET otp_hash=?, otp_salt=?, expires=?, attempts=0, last_sent=? "
                  "WHERE email=?", (otp_hash, otp_salt, expires, time.time(), email))


def bump_pending_attempts(email: str) -> None:
    with db() as c:
        c.execute("UPDATE pending_signups SET attempts = attempts + 1 WHERE email=?", (email,))


def delete_pending(email: str) -> None:
    with db() as c:
        c.execute("DELETE FROM pending_signups WHERE email=?", (email,))