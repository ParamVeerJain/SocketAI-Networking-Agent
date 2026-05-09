"""Semantic memory: stable user facts in SQLite."""
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import List, Dict

SQLITE_PATH = os.getenv("SQLITE_PATH", "/data/sqlite/semantic.db")
os.makedirs(os.path.dirname(SQLITE_PATH), exist_ok=True)


@contextmanager
def conn():
    c = sqlite3.connect(SQLITE_PATH)
    c.row_factory = sqlite3.Row
    try: yield c; c.commit()
    finally: c.close()


def init_db():
    with conn() as c:
        c.execute("""
            CREATE TABLE IF NOT EXISTS facts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                category TEXT NOT NULL,    -- identity|preference|environment|skill
                key TEXT NOT NULL,
                value TEXT NOT NULL,
                confidence REAL DEFAULT 0.8,
                source_session TEXT,
                created_at TEXT,
                updated_at TEXT,
                UNIQUE(user_id, category, key)
            )
        """)


def upsert_fact(user_id: str, category: str, key: str, value: str,
                source_session: str = "", confidence: float = 0.8):
    now = datetime.utcnow().isoformat()
    with conn() as c:
        c.execute("""
            INSERT INTO facts (user_id, category, key, value, confidence, source_session, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, category, key) DO UPDATE SET
                value=excluded.value, confidence=excluded.confidence,
                source_session=excluded.source_session, updated_at=excluded.updated_at
        """, (user_id, category, key, value, confidence, source_session, now, now))


def get_facts(user_id: str) -> List[Dict]:
    with conn() as c:
        rows = c.execute(
            "SELECT category, key, value, confidence FROM facts WHERE user_id=? ORDER BY category, key",
            (user_id,)
        ).fetchall()
    return [dict(r) for r in rows]


def facts_as_text(user_id: str) -> str:
    facts = get_facts(user_id)
    if not facts: return ""
    by_cat: Dict[str, List[str]] = {}
    for f in facts:
        by_cat.setdefault(f["category"], []).append(f"{f['key']}: {f['value']}")
    return "\n".join(f"[{cat}] " + "; ".join(items) for cat, items in by_cat.items())


init_db()