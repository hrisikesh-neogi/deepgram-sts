import sqlite3
from datetime import datetime

DB_PATH = "sqlite.db"
TABLE_NAME = "session_summaries"

# Ensure table exists
conn = sqlite3.connect(DB_PATH)
c = conn.cursor()
c.execute(f"""
CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
    session_id TEXT PRIMARY KEY,
    summary TEXT,
    updated_at TEXT
)
""")
conn.commit()
conn.close()

def save_summary(session_id: str, summary: str):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(f"""
    INSERT INTO {TABLE_NAME} (session_id, summary, updated_at)
    VALUES (?, ?, ?)
    ON CONFLICT(session_id) DO UPDATE SET summary=excluded.summary, updated_at=excluded.updated_at
    """, (session_id, summary, datetime.utcnow().isoformat()))
    conn.commit()
    conn.close()

def get_summary(session_id: str):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(f"SELECT summary FROM {TABLE_NAME} WHERE session_id=?", (session_id,))
    row = c.fetchone()
    conn.close()
    return row[0] if row else ""
