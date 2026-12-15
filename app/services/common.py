"""Shared helpers for demo store validation and audit logging."""

import sqlite3
from datetime import datetime, timezone

from fastapi import HTTPException, status

from app.config import get_settings


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def get_demo_store(conn: sqlite3.Connection, requested_store_id: str | None = None) -> sqlite3.Row:
    """Resolve and validate the single configured demo store."""
    settings = get_settings()
    target_id = requested_store_id or settings.demo_store_id
    if target_id != settings.demo_store_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown store '{target_id}'. Only demo store '{settings.demo_store_id}' is active.",
        )

    store = conn.execute(
        "SELECT * FROM stores WHERE store_id = ?",
        (target_id,),
    ).fetchone()
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Demo store is not initialized in the database.",
        )
    return store


def log_automation_event(
    conn: sqlite3.Connection,
    store_id: str,
    event_type: str,
    action: str,
    status_label: str,
    details: str | None = None,
) -> None:
    """Persist an auditable automation event in SQLite."""
    conn.execute(
        """
        INSERT INTO automation_logs (store_id, event_type, action, status, details, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (store_id, event_type, action, status_label, details, utc_now_iso()),
    )

