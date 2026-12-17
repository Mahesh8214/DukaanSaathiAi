"""MongoDB Atlas connection and index initialization using pymongo."""

from typing import Any

import certifi
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.database import Database

from app.config import get_settings

_CLIENTS: dict[str, MongoClient[dict[str, Any]]] = {}


def get_client(mongodb_uri: str | None = None) -> MongoClient[dict[str, Any]]:
    """Return a cached pymongo MongoClient for the configured MONGODB_URI."""
    uri = (mongodb_uri if mongodb_uri is not None else get_settings().mongodb_uri).strip()
    if not uri:
        raise RuntimeError("MONGODB_URI environment variable is required for MongoDB connection.")

    if uri not in _CLIENTS:
        kwargs: dict[str, Any] = {"serverSelectionTimeoutMS": 10000}
        if uri.startswith("mongodb+srv://") or "tls=true" in uri.lower() or "ssl=true" in uri.lower():
            kwargs["tlsCAFile"] = certifi.where()
        _CLIENTS[uri] = MongoClient(uri, **kwargs)
    return _CLIENTS[uri]


def get_database(
    db_name: str | None = None,
    mongodb_uri: str | None = None,
) -> Database[dict[str, Any]]:
    """Return the target pymongo Database instance."""
    client = get_client(mongodb_uri)
    resolved_name = (db_name or get_settings().mongodb_db_name or "dukaansaathi").strip()
    return client[resolved_name]


def init_db(
    db_name: str | None = None,
    mongodb_uri: str | None = None,
) -> Database[dict[str, Any]]:
    """Ensure required MongoDB indexes exist idempotently across the 6 collections."""
    db = get_database(db_name=db_name, mongodb_uri=mongodb_uri)
    db["shops"].create_index([("phone", ASCENDING)], unique=True)
    db["shops"].create_index([("phone_digits", ASCENDING)], unique=True, sparse=True)
    db["shops"].create_index([("store_id", ASCENDING)], sparse=True)
    db["inventory"].create_index(
        [("shop_phone", ASCENDING), ("product_name_lower", ASCENDING)],
        unique=True,
    )
    db["suppliers"].create_index([("supplier_id", ASCENDING)], unique=True)
    db["quotations"].create_index([("quote_id", ASCENDING)], unique=True)
    db["quotations"].create_index([("shop_phone", ASCENDING), ("replenishment_id", ASCENDING)])
    db["purchase_orders"].create_index([("order_id", ASCENDING)], unique=True)
    db["purchase_orders"].create_index([("shop_phone", ASCENDING), ("order_id", ASCENDING)])
    db["conversations"].create_index([("shop_phone", ASCENDING), ("created_at", DESCENDING)])
    return db


def close_clients() -> None:
    """Close cached MongoClient instances."""
    for client in _CLIENTS.values():
        client.close()
    _CLIENTS.clear()
