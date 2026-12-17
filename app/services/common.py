"""Shared helpers for shop resolution and conversation/audit logging in MongoDB."""

from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from pymongo.database import Database

from app.config import get_settings
from app.schemas import extract_phone_digits


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def resolve_shop(
    db: Database[dict[str, Any]],
    phone: str | None = None,
    store_id: str | None = None,
) -> dict[str, Any]:
    """Resolve a shop strictly by phone when provided, or fallback to demo store_id."""
    if phone is not None:
        digits = extract_phone_digits(phone)
        shop = db["shops"].find_one(
            {"$or": [{"phone": phone}, {"phone_digits": digits}]}
        )
        if shop is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Shop with phone '{phone}' is not registered.",
            )
        return shop

    settings = get_settings()
    target_id = store_id or settings.demo_store_id
    if target_id != settings.demo_store_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown store '{target_id}'. Only demo store '{settings.demo_store_id}' is active.",
        )

    shop = db["shops"].find_one({"store_id": target_id})
    if shop is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Demo shop is not initialized in the database.",
        )
    return shop


def log_conversation_event(
    db: Database[dict[str, Any]],
    shop_phone: str,
    event_type: str,
    action: str,
    status_label: str,
    details: str | None = None,
) -> None:
    """Persist an auditable conversation/automation event in the conversations collection."""
    db["conversations"].insert_one(
        {
            "shop_phone": shop_phone,
            "event_type": event_type,
            "action": action,
            "status": status_label,
            "details": details,
            "created_at": utc_now_iso(),
        }
    )
