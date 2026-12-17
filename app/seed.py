"""Seed the single demo store, sample products, and 3 simulated suppliers into MongoDB."""

import csv
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pymongo.database import Database

from app.config import get_settings
from app.database import init_db

SAMPLE_DATA_DIR = Path(__file__).resolve().parent.parent / "sample_data"


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def _is_database_empty(db: Database[dict[str, Any]]) -> bool:
    """Return True only when core collections contain no documents."""
    return (
        db["stores"].count_documents({}, limit=1) == 0
        and db["products"].count_documents({}, limit=1) == 0
        and db["suppliers"].count_documents({}, limit=1) == 0
    )


def seed_demo_data(db_name: str | None = None, mongodb_uri: str | None = None) -> None:
    """Ensure indexes exist and seed sample data only if the database is empty."""
    db = init_db(db_name=db_name, mongodb_uri=mongodb_uri)
    if not _is_database_empty(db):
        return

    settings = get_settings()
    now = utc_now_iso()

    db["stores"].insert_one(
        {
            "store_id": settings.demo_store_id,
            "store_name": settings.demo_store_name,
            "owner_phone": "+919876543210",
            "location": "Jodhpur",
            "preferred_language": "Hinglish",
            "budget_limit": settings.demo_budget_limit,
            "created_at": now,
        }
    )

    products_csv = SAMPLE_DATA_DIR / "products.csv"
    product_docs: list[dict[str, Any]] = []
    with products_csv.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            name = row["product_name"].strip()
            product_docs.append(
                {
                    "store_id": settings.demo_store_id,
                    "product_name": name,
                    "product_name_lower": name.lower(),
                    "current_stock": float(row["current_stock"]),
                    "minimum_stock": float(row["minimum_stock"]),
                    "target_stock": float(row["target_stock"]),
                    "unit": row["unit"].strip(),
                    "target_unit_price": float(row["target_unit_price"]),
                    "max_unit_price": float(row["max_unit_price"]),
                    "updated_at": now,
                }
            )
    if product_docs:
        db["products"].insert_many(product_docs)

    suppliers_csv = SAMPLE_DATA_DIR / "suppliers.csv"
    supplier_docs: list[dict[str, Any]] = []
    with suppliers_csv.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            supplier_docs.append(
                {
                    "supplier_id": row["supplier_id"].strip(),
                    "supplier_name": row["supplier_name"].strip(),
                    "phone": row["phone"].strip(),
                    "address": row["address"].strip(),
                    "authorized": int(row["authorized"]) == 1,
                    "reliability_score": float(row["reliability_score"]),
                    "delivery_charge": float(row["delivery_charge"]),
                    "delivery_days": int(row["delivery_days"]),
                    "pricing_multiplier": float(row["pricing_multiplier"]),
                    "accepts_counteroffer": int(row["accepts_counteroffer"]) == 1,
                    "created_at": now,
                }
            )
    if supplier_docs:
        db["suppliers"].insert_many(supplier_docs)

    db["automation_logs"].insert_one(
        {
            "store_id": settings.demo_store_id,
            "event_type": "SYSTEM_SEED",
            "action": "Initialized demo store, products, and 3 suppliers",
            "status": "SUCCESS",
            "details": settings.demo_store_name,
            "created_at": now,
        }
    )
