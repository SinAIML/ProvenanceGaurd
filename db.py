"""
Audit Log — SQLite Storage Layer
==================================
Implements the Audit Log System Architecture from planning.md.

Schema (audit_logs table):
  content_id      TEXT PRIMARY KEY
  creator_id      TEXT
  timestamp       TEXT  (ISO 8601 UTC)
  attribution     TEXT  ("human-written" | "unsure" | "AI-generated")
  confidence      REAL
  llm_score       REAL
  signal_2_score  REAL
  status          TEXT  ("classified" | "under_review")
  appeal_reasoning TEXT

Threading contract:
  write_log() and update_log_status() are designed to be called inside
  background threads. Each call opens its own short-lived connection,
  commits, and closes — preventing sqlite3.ProgrammingError from shared
  connection state across threads.
"""

import os
import sqlite3
from datetime import datetime, timezone

DB_PATH = os.getenv("DB_PATH", "provenance_guard.db")


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS audit_logs (
    content_id       TEXT PRIMARY KEY,
    creator_id       TEXT NOT NULL,
    timestamp        TEXT NOT NULL,
    attribution      TEXT,
    confidence       REAL,
    llm_score        REAL,
    signal_2_score   REAL,
    status           TEXT NOT NULL DEFAULT 'classified',
    appeal_reasoning TEXT
)
"""


def init_db() -> None:
    """Create the audit_logs table if it does not already exist."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute(_CREATE_TABLE)
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Write operations (designed for background threads)
# ---------------------------------------------------------------------------

def write_log(payload: dict) -> None:
    """
    INSERT a new classification event into the audit log.

    Expected payload keys:
      content_id, creator_id, attribution, confidence,
      llm_score, signal_2_score
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            """
            INSERT OR REPLACE INTO audit_logs
              (content_id, creator_id, timestamp, attribution,
               confidence, llm_score, signal_2_score, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'classified')
            """,
            (
                payload["content_id"],
                payload["creator_id"],
                datetime.now(timezone.utc).isoformat(),
                payload.get("attribution"),
                payload.get("confidence"),
                payload.get("llm_score"),
                payload.get("signal_2_score"),
            ),
        )
        conn.commit()
        conn.close()
    except Exception as exc:
        print(f"[audit_log] write_log failed: {exc}")


def update_appeal(content_id: str, reasoning: str) -> None:
    """
    UPDATE an existing audit log entry to status='under_review' and
    store the creator's appeal reasoning.
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            """
            UPDATE audit_logs
               SET status = 'under_review',
                   appeal_reasoning = ?,
                   timestamp = ?
             WHERE content_id = ?
            """,
            (reasoning, datetime.now(timezone.utc).isoformat(), content_id),
        )
        conn.commit()
        conn.close()
    except Exception as exc:
        print(f"[audit_log] update_appeal failed: {exc}")


# ---------------------------------------------------------------------------
# Read operations (called synchronously from Flask routes)
# ---------------------------------------------------------------------------

def get_entry(content_id: str) -> dict | None:
    """
    Return the audit log entry for content_id, or None if not found.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        "SELECT * FROM audit_logs WHERE content_id = ?", (content_id,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def get_recent_logs(limit: int = 10) -> list[dict]:
    """
    Return the most recent audit log entries (newest first).
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT * FROM audit_logs ORDER BY timestamp DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
