"""Automated tests for the DukaanSaathi AI MVP."""

import os

import pytest
from fastapi.testclient import TestClient

from app.database import get_database
from app.main import app
from app.seed import seed_demo_data

TOKEN = "test-secret-token"
AUTH_HEADERS = {"Authorization": f"Bearer {TOKEN}"}
COLLECTIONS = (
    "stores",
    "products",
    "suppliers",
    "replenishment_requests",
    "quotations",
    "purchase_orders",
    "automation_logs",
)


def _clear_database(db_name: str) -> None:
    db = get_database(db_name=db_name)
    for col in COLLECTIONS:
        db[col].delete_many({})


@pytest.fixture()
def client(monkeypatch):
    prod_db = os.getenv("MONGODB_DB_NAME", "dukaansaathi")
    test_db_name = os.getenv("MONGODB_TEST_DB_NAME", "dukaansaathi_test")
    assert test_db_name != prod_db, "Tests must run against a separate test database."

    monkeypatch.setenv("MONGODB_DB_NAME", test_db_name)
    monkeypatch.setenv("API_BEARER_TOKEN", TOKEN)
    monkeypatch.setenv("DEMO_BUDGET_LIMIT", "10000.0")

    _clear_database(test_db_name)
    seed_demo_data(db_name=test_db_name)
    with TestClient(app) as test_client:
        yield test_client
    _clear_database(test_db_name)


def test_root_and_health_are_public(client: TestClient):
    root_res = client.get("/")
    assert root_res.status_code == 200
    assert root_res.json()["docs_url"] == "/docs"

    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


@pytest.mark.parametrize(
    "method,path,payload",
    [
        ("POST", "/inventory/update", {"items": [{"product_name": "Sugar", "quantity": 4}]}),
        ("POST", "/kipps/inventory/update", {"product": "Sugar", "quantity": 4, "unit": "kg"}),
        ("GET", "/inventory/low-stock", None),
        ("GET", "/kipps/inventory/low-stock", None),
        ("POST", "/replenishment/quotes", {}),
        ("POST", "/kipps/replenishment/quotes", None),
        ("POST", "/orders/approve", {"order_id": "ORD-NONE", "decision": "APPROVE"}),
        ("POST", "/kipps/orders/approve", {"order_id": "ORD-NONE", "decision": "APPROVE"}),
    ],
)
def test_endpoints_require_valid_bearer_token(client: TestClient, method: str, path: str, payload):
    res_missing = client.request(method, path, json=payload)
    assert res_missing.status_code == 401

    res_wrong = client.request(
        method,
        path,
        json=payload,
        headers={"Authorization": "Bearer wrong-token"},
    )
    assert res_wrong.status_code == 401


def test_inventory_update_and_low_stock_detection(client: TestClient):
    # Initially Toor Dal (3 < 6) is low stock from sample data
    initial_low = client.get("/inventory/low-stock", headers=AUTH_HEADERS)
    assert initial_low.status_code == 200
    assert initial_low.json()["low_stock_count"] == 1
    assert initial_low.json()["products"][0]["product_name"] == "Toor Dal"

    # Update Sugar to 4 kg and Cooking Oil to 2 litre (PRD demo scenario)
    update_res = client.post(
        "/inventory/update",
        headers=AUTH_HEADERS,
        json={
            "items": [
                {"product_name": "Sugar", "quantity": 4, "mode": "set"},
                {"product_name": "Cooking Oil", "quantity": 2, "mode": "set"},
            ]
        },
    )
    assert update_res.status_code == 200
    body = update_res.json()
    assert body["store_name"] == "Mahesh General Store"
    assert body["updated_count"] == 2
    assert body["low_stock_triggered"] == 2

    low_res = client.get("/inventory/low-stock", headers=AUTH_HEADERS)
    assert low_res.status_code == 200
    low_data = low_res.json()
    assert low_data["low_stock_count"] == 3
    by_name = {p["product_name"]: p for p in low_data["products"]}
    assert by_name["Sugar"]["suggested_reorder"] == 16.0
    assert by_name["Cooking Oil"]["suggested_reorder"] == 18.0
    assert by_name["Cooking Oil"]["severity"] == "CRITICAL"


def test_inventory_add_subtract_and_validation(client: TestClient):
    add_res = client.post(
        "/inventory/update",
        headers=AUTH_HEADERS,
        json={"items": [{"product_name": "Toor Dal", "quantity": 10, "mode": "add"}]},
    )
    assert add_res.status_code == 200
    assert add_res.json()["items"][0]["current_stock"] == 13.0
    assert add_res.json()["items"][0]["is_low_stock"] is False

    bad_sub = client.post(
        "/inventory/update",
        headers=AUTH_HEADERS,
        json={"items": [{"product_name": "Sugar", "quantity": 999, "mode": "subtract"}]},
    )
    assert bad_sub.status_code == 400

    bad_store = client.get("/inventory/low-stock?store_id=OTHER-STORE", headers=AUTH_HEADERS)
    assert bad_store.status_code == 404


def test_replenishment_quotes_3_suppliers_1_counteroffer_and_order_approval(client: TestClient):
    # Trigger low stock on Sugar (4 kg -> reorder 16 kg) and Cooking Oil (2 L -> reorder 18 L)
    client.post(
        "/inventory/update",
        headers=AUTH_HEADERS,
        json={
            "items": [
                {"product_name": "Sugar", "quantity": 4},
                {"product_name": "Cooking Oil", "quantity": 2},
            ]
        },
    )

    quotes_res = client.post("/replenishment/quotes", headers=AUTH_HEADERS, json={})
    assert quotes_res.status_code == 200
    q_data = quotes_res.json()

    assert len(q_data["quotes"]) == 3
    negotiated_quotes = [q for q in q_data["quotes"] if q["negotiated"]]
    non_negotiated_quotes = [q for q in q_data["quotes"] if not q["negotiated"]]
    assert len(negotiated_quotes) == 1
    assert len(non_negotiated_quotes) == 2

    neg = negotiated_quotes[0]
    assert neg["negotiation_status"] == "COUNTER_ACCEPTED"
    assert neg["counteroffer_total"] is not None
    assert neg["final_subtotal"] < neg["initial_subtotal"]

    recommended = [q for q in q_data["quotes"] if q["is_recommended"]]
    assert len(recommended) == 1
    assert recommended[0]["quote_id"] == q_data["recommended_quote_id"]

    order_id = q_data["pending_order_id"]

    # Approve the pending order
    approve_res = client.post(
        "/orders/approve",
        headers=AUTH_HEADERS,
        json={"order_id": order_id, "decision": "APPROVE", "approver_note": "Approved via WhatsApp"},
    )
    assert approve_res.status_code == 200
    a_data = approve_res.json()
    assert a_data["approval_status"] == "APPROVED"
    assert a_data["order_status"] == "DISPATCHED"
    assert a_data["quote_id"] == q_data["recommended_quote_id"]

    # Duplicate approval must be rejected with 409
    dup_res = client.post(
        "/orders/approve",
        headers=AUTH_HEADERS,
        json={"order_id": order_id, "decision": "APPROVE"},
    )
    assert dup_res.status_code == 409


def test_order_rejection_and_alternate_quote(client: TestClient):
    quotes_res = client.post(
        "/replenishment/quotes",
        headers=AUTH_HEADERS,
        json={"items": [{"product_name": "Sugar", "quantity": 10}]},
    )
    assert quotes_res.status_code == 200
    q_data = quotes_res.json()
    order_id = q_data["pending_order_id"]
    alt_quote = next(q for q in q_data["quotes"] if not q["is_recommended"])

    reject_res = client.post(
        "/orders/approve",
        headers=AUTH_HEADERS,
        json={
            "order_id": order_id,
            "decision": "REJECT",
            "quote_id": alt_quote["quote_id"],
            "approver_note": "Will check local market",
        },
    )
    assert reject_res.status_code == 200
    r_data = reject_res.json()
    assert r_data["approval_status"] == "REJECTED"
    assert r_data["order_status"] == "CANCELLED"
    assert r_data["quote_id"] == alt_quote["quote_id"]


def test_budget_limit_enforced_on_approval(client: TestClient):
    # Default demo store budget limit is INR 10,000.0; 100 L of Cooking Oil exceeds it.
    quotes_res = client.post(
        "/replenishment/quotes",
        headers=AUTH_HEADERS,
        json={"items": [{"product_name": "Cooking Oil", "quantity": 100}]},
    )
    assert quotes_res.status_code == 200
    order_id = quotes_res.json()["pending_order_id"]

    approve_res = client.post(
        "/orders/approve",
        headers=AUTH_HEADERS,
        json={"order_id": order_id, "decision": "APPROVE"},
    )
    assert approve_res.status_code == 400
    assert "budget limit" in approve_res.json()["detail"].lower()


def test_kipps_inventory_update_preserves_thresholds_and_prices(client: TestClient):
    db = get_database()
    before_doc = db["products"].find_one(
        {"store_id": "STORE-001", "product_name": "Sugar"},
        {"_id": 0, "minimum_stock": 1, "target_stock": 1, "target_unit_price": 1, "max_unit_price": 1},
    )

    res = client.post(
        "/kipps/inventory/update",
        headers=AUTH_HEADERS,
        json={"product": "Sugar", "quantity": 4, "unit": "kg"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["store_id"] == "STORE-001"
    assert body["updated_count"] == 1
    assert body["low_stock_triggered"] == 1
    item = body["items"][0]
    assert item["product_name"] == "Sugar"
    assert item["current_stock"] == 4.0
    assert item["unit"] == "kg"
    assert item["is_low_stock"] is True
    assert item["suggested_reorder"] == 16.0

    after_doc = db["products"].find_one(
        {"store_id": "STORE-001", "product_name": "Sugar"},
        {"_id": 0, "minimum_stock": 1, "target_stock": 1, "target_unit_price": 1, "max_unit_price": 1},
    )
    assert after_doc == before_doc


def test_kipps_short_endpoints_flow(client: TestClient):
    import time

    client.post(
        "/kipps/inventory/update",
        headers=AUTH_HEADERS,
        json={"product": "Sugar", "quantity": 4, "unit": "kg"},
    )

    t0 = time.monotonic()
    low_res = client.get("/kipps/inventory/low-stock", headers=AUTH_HEADERS)
    assert time.monotonic() - t0 < 5.0
    assert low_res.status_code == 200
    low_body = low_res.json()
    assert low_body["store_id"] == "STORE-001"
    assert low_body["low_stock_count"] == 2
    assert set(low_body["products"][0].keys()) == {
        "product",
        "current_stock",
        "minimum_stock",
        "unit",
        "suggested_reorder",
        "severity",
    }

    t1 = time.monotonic()
    quotes_res = client.post("/kipps/replenishment/quotes", headers=AUTH_HEADERS)
    assert time.monotonic() - t1 < 5.0
    assert quotes_res.status_code == 200
    q_body = quotes_res.json()
    assert q_body["store_id"] == "STORE-001"
    assert len(q_body["quotes"]) == 3
    assert sum(1 for q in q_body["quotes"] if q["negotiated"]) == 1
    assert "line_items" not in q_body["quotes"][0]
    assert q_body["recommended_total"] > 0

    t2 = time.monotonic()
    approve_res = client.post(
        "/kipps/orders/approve",
        headers=AUTH_HEADERS,
        json={"order_id": q_body["pending_order_id"], "decision": "APPROVE"},
    )
    assert time.monotonic() - t2 < 5.0
    assert approve_res.status_code == 200
    a_body = approve_res.json()
    assert a_body["store_id"] == "STORE-001"
    assert a_body["approval_status"] == "APPROVED"
    assert a_body["order_status"] == "DISPATCHED"


def test_seed_does_not_overwrite_existing_data(client: TestClient):
    update_res = client.post(
        "/kipps/inventory/update",
        headers=AUTH_HEADERS,
        json={"product": "Sugar", "quantity": 4, "unit": "kg"},
    )
    assert update_res.status_code == 200

    # Simulate an app restart calling seed_demo_data() again
    seed_demo_data()

    db = get_database()
    sugar = db["products"].find_one({"store_id": "STORE-001", "product_name": "Sugar"})
    assert sugar is not None
    assert sugar["current_stock"] == 4.0


def test_chat_page_serves_whatsapp_ui_without_token(client: TestClient):
    res = client.get("/chat")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    html = res.text
    assert "/kipps/inventory/update" in html
    assert "/kipps/inventory/low-stock" in html
    assert "/kipps/replenishment/quotes" in html
    assert "/kipps/orders/approve" in html
    assert "dukaansaathi-demo-token" not in html
    assert TOKEN not in html
