"""Seed the single demo store, sample products, and 3 simulated suppliers."""

import csv
from datetime import datetime, timezone
from pathlib import Path

from app.config import get_settings
from app.database import db_session, init_db

SAMPLE_DATA_DIR = Path(__file__).resolve().parent.parent / "sample_data"


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def seed_demo_data(db_path: str | None = None) -> None:
    """Initialize schema and populate sample data if the demo store is missing."""
    init_db(db_path)
    settings = get_settings()
    now = utc_now_iso()

    with db_session(db_path) as conn:
        existing = conn.execute(
            "SELECT store_id FROM stores WHERE store_id = ?",
            (settings.demo_store_id,),
        ).fetchone()
        if existing:
            return

        conn.execute(
            """
            INSERT INTO stores (
                store_id, store_name, owner_phone, location,
                preferred_language, budget_limit, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                settings.demo_store_id,
                settings.demo_store_name,
                "+919876543210",
                "Jodhpur",
                "Hinglish",
                settings.demo_budget_limit,
                now,
            ),
        )

        products_csv = SAMPLE_DATA_DIR / "products.csv"
        with products_csv.open("r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                conn.execute(
                    """
                    INSERT INTO products (
                        store_id, product_name, current_stock, minimum_stock,
                        target_stock, unit, target_unit_price, max_unit_price, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        settings.demo_store_id,
                        row["product_name"],
                        float(row["current_stock"]),
                        float(row["minimum_stock"]),
                        float(row["target_stock"]),
                        row["unit"],
                        float(row["target_unit_price"]),
                        float(row["max_unit_price"]),
                        now,
                    ),
                )

        suppliers_csv = SAMPLE_DATA_DIR / "suppliers.csv"
        with suppliers_csv.open("r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                conn.execute(
                    """
                    INSERT INTO suppliers (
                        supplier_id, supplier_name, phone, address, authorized,
                        reliability_score, delivery_charge, delivery_days,
                        pricing_multiplier, accepts_counteroffer, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row["supplier_id"],
                        row["supplier_name"],
                        row["phone"],
                        row["address"],
                        int(row["authorized"]),
                        float(row["reliability_score"]),
                        float(row["delivery_charge"]),
                        int(row["delivery_days"]),
                        float(row["pricing_multiplier"]),
                        int(row["accepts_counteroffer"]),
                        now,
                    ),
                )

        conn.execute(
            """
            INSERT INTO automation_logs (store_id, event_type, action, status, details, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                settings.demo_store_id,
                "SYSTEM_SEED",
                "Initialized demo store, products, and 3 suppliers",
                "SUCCESS",
                settings.demo_store_name,
                now,
            ),
        )

