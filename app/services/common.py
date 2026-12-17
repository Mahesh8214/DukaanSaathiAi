"""Shared helpers for demo store validation and audit logging in MongoDB."""

from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from pymongo.database import Database

from app.config import get_settings


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def get_demo_store(
    db: Database[dict[str, Any]],
    requested_store_id: str | None = None,
) -> dict[str, Any]:
    """Resolve and validate the single configured demo store."""
    settings = get_settings()
    target_id = requested_store_id or settings.demo_store_id
    if target_id != settings.demo_store_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown store '{target_id}'. Only demo store '{settings.demo_store_id}' is active.",
        )

    store = db["stores"].find_one({"store_id": target_id})
    if store is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Demo store is not initialized in the database.",
        )
    return store


def log_automation_event(
    db: Database[dict[str, Any]],
    store_id: str,
    event_type: str,
    action: str,
    status_label: str,
    details: str | None = None,
) -> None:
    """Persist an auditable automation event in MongoDB."""
    db["automation_logs"].insert_one(
        {
            "store_id": store_id,
            "event_type": event_type,
            "action": action,
            "status": status_label,
            "details": details,
            "created_at": utc_now_iso(),
        }
    )
