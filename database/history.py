"""Historique des conversations. Chaque requête est filtrée par utilisateur."""
import json
import time
import uuid

from database.core import db


def create_conversation(user: str, title: str) -> str:
    cid, now = uuid.uuid4().hex[:12], time.time()
    with db() as c:
        c.execute("INSERT INTO conversations VALUES (?,?,?,?,?)", (cid, user, title, now, now))
    return cid


def list_conversations(user: str, limit: int = 30) -> list:
    with db() as c:
        rows = c.execute("SELECT id, title FROM conversations WHERE user=? "
                         "ORDER BY updated DESC LIMIT ?", (user, limit)).fetchall()
    return [dict(r) for r in rows]


def get_messages(conv_id: str, user: str) -> list:
    with db() as c:
        rows = c.execute("SELECT m.role, m.content, m.sources FROM messages m "
                         "JOIN conversations v ON v.id = m.conv_id "
                         "WHERE m.conv_id=? AND v.user=? ORDER BY m.id", (conv_id, user)).fetchall()
    return [{"role": r["role"], "content": r["content"], "sources": json.loads(r["sources"])}
            for r in rows]


def add_message(conv_id: str, role: str, content: str, sources: list | None = None) -> None:
    now = time.time()
    with db() as c:
        c.execute("INSERT INTO messages(conv_id, role, content, sources, ts) VALUES (?,?,?,?,?)",
                  (conv_id, role, content, json.dumps(sources or [], ensure_ascii=False), now))
        c.execute("UPDATE conversations SET updated=? WHERE id=?", (now, conv_id))


def delete_conversation(conv_id: str, user: str) -> bool:
    """Supprime une conversation et ses messages. Vérifie que l'utilisateur en est le propriétaire."""
    with db() as c:
        owner = c.execute("SELECT 1 FROM conversations WHERE id=? AND user=?",
                          (conv_id, user)).fetchone()
        if not owner:
            return False
        c.execute("DELETE FROM messages WHERE conv_id=?", (conv_id,))
        c.execute("DELETE FROM conversations WHERE id=? AND user=?", (conv_id, user))
    return True