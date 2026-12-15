"""SQLite database connection and schema initialization."""

import sqlite3
from contextlib import contextmanager
from typing import Iterator

from app.config import get_settings


def get_connection(db_path: str | None = None) -> sqlite3.Connection:
    """Create a SQLite connection with row factory and foreign keys enabled."""
    path = db_path or get_settings().database_path
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def db_session(db_path: str | None = None) -> Iterator[sqlite3.Connection]:
    """Context manager yielding a SQLite connection with automatic commit/rollback."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS stores (
    store_id TEXT PRIMARY KEY,
    store_name TEXT NOT NULL,
    owner_phone TEXT NOT NULL,
    location TEXT NOT NULL,
    preferred_language TEXT NOT NULL DEFAULT 'Hinglish',
    budget_limit REAL NOT NULL DEFAULT 10000.0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    product_id INTEGER PRIMARY KEY AUTOINCREMENT,
    store_id TEXT NOT NULL,
    product_name TEXT NOT NULL,
    current_stock REAL NOT NULL,
    minimum_stock REAL NOT NULL,
    target_stock REAL NOT NULL,
    unit TEXT NOT NULL,
    target_unit_price REAL NOT NULL,
    max_unit_price REAL NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(store_id, product_name),
    FOREIGN KEY(store_id) REFERENCES stores(store_id)
);

CREATE TABLE IF NOT EXISTS suppliers (
    supplier_id TEXT PRIMARY KEY,
    supplier_name TEXT NOT NULL,
    phone TEXT NOT NULL,
    address TEXT NOT NULL,
    authorized INTEGER NOT NULL DEFAULT 1,
    reliability_score REAL NOT NULL,
    delivery_charge REAL NOT NULL,
    delivery_days INTEGER NOT NULL,
    pricing_multiplier REAL NOT NULL DEFAULT 1.0,
    accepts_counteroffer INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS replenishment_requests (
    replenishment_id TEXT PRIMARY KEY,
    store_id TEXT NOT NULL,
    items_json TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(store_id) REFERENCES stores(store_id)
);

CREATE TABLE IF NOT EXISTS quotations (
    quote_id TEXT PRIMARY KEY,
    replenishment_id TEXT NOT NULL,
    store_id TEXT NOT NULL,
    supplier_id TEXT NOT NULL,
    items_json TEXT NOT NULL,
    initial_subtotal REAL NOT NULL,
    final_subtotal REAL NOT NULL,
    delivery_charge REAL NOT NULL,
    total_landed_cost REAL NOT NULL,
    delivery_days INTEGER NOT NULL,
    availability_ratio REAL NOT NULL,
    score REAL NOT NULL,
    negotiated INTEGER NOT NULL DEFAULT 0,
    counteroffer_total REAL,
    negotiation_status TEXT NOT NULL,
    negotiation_note TEXT,
    is_recommended INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY(replenishment_id) REFERENCES replenishment_requests(replenishment_id),
    FOREIGN KEY(store_id) REFERENCES stores(store_id),
    FOREIGN KEY(supplier_id) REFERENCES suppliers(supplier_id)
);

CREATE TABLE IF NOT EXISTS purchase_orders (
    order_id TEXT PRIMARY KEY,
    store_id TEXT NOT NULL,
    replenishment_id TEXT NOT NULL,
    quote_id TEXT NOT NULL,
    supplier_id TEXT NOT NULL,
    items_json TEXT NOT NULL,
    total_amount REAL NOT NULL,
    approval_status TEXT NOT NULL DEFAULT 'PENDING',
    order_status TEXT NOT NULL DEFAULT 'AWAITING_APPROVAL',
    approver_note TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY(store_id) REFERENCES stores(store_id),
    FOREIGN KEY(replenishment_id) REFERENCES replenishment_requests(replenishment_id),
    FOREIGN KEY(quote_id) REFERENCES quotations(quote_id),
    FOREIGN KEY(supplier_id) REFERENCES suppliers(supplier_id)
);

CREATE TABLE IF NOT EXISTS automation_logs (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    store_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    action TEXT NOT NULL,
    status TEXT NOT NULL,
    details TEXT,
    created_at TEXT NOT NULL
);
"""


def init_db(db_path: str | None = None) -> None:
    """Create all SQLite tables if they do not exist."""
    with db_session(db_path) as conn:
        conn.executescript(SCHEMA_SQL)

