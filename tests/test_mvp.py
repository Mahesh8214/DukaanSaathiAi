"""Automated tests for the DukaanSaathi AI MVP."""

import os

import pytest
from fastapi.testclient import TestClient

from app.database import get_database
from app.main import app
from app.seed import seed_demo_data

TOKEN = "test-secret-token"
AUTH_HEADERS = {"Authorization": f"Bearer {TOKEN}"}
DEMO_PHONE = "+919876543210"
COLLECTIONS = (
    "shops",
    "inventory",
    "suppliers",
    "quotations",
    "purchase_orders",
    "conversations",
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
        ("GET", "/inventory/low-stock", None),
        ("POST", "/replenishment/quotes", {}),
        ("POST", "/orders/approve", {"order_id": "ORD-NONE", "decision": "APPROVE"}),
        ("POST", "/kipps/shop/status", {"phone": DEMO_PHONE}),
        (
            "POST",
            "/kipps/shop/register",
            {"phone": "+919900009999", "shop_name": "Test", "owner_name": "Owner", "city": "Jaipur"},
        ),
        (
            "POST",
            "/kipps/products/add",
            {"phone": DEMO_PHONE, "product": "Salt", "quantity": 10, "unit": "pack"},
        ),
        (
            "POST",
            "/kipps/inventory/update",
            {"phone": DEMO_PHONE, "product": "Sugar", "quantity": 4, "unit": "kg"},
        ),
        ("GET", f"/kipps/inventory/low-stock?phone={DEMO_PHONE}", None),
        ("POST", "/kipps/replenishment/quotes", {"phone": DEMO_PHONE}),
        (
            "POST",
            "/kipps/orders/approve",
            {"phone": DEMO_PHONE, "order_id": "ORD-NONE", "decision": "APPROVE"},
        ),
        ("POST", "/kipps/orders/receive", {"phone": DEMO_PHONE, "order_id": "ORD-NONE"}),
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
    before_doc = db["inventory"].find_one(
        {"shop_phone": DEMO_PHONE, "product_name": "Sugar"},
        {"_id": 0, "minimum_stock": 1, "target_stock": 1, "target_unit_price": 1, "max_unit_price": 1},
    )

    res = client.post(
        "/kipps/inventory/update",
        headers=AUTH_HEADERS,
        json={"phone": DEMO_PHONE, "product": "Sugar", "quantity": 4, "unit": "kg"},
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

    after_doc = db["inventory"].find_one(
        {"shop_phone": DEMO_PHONE, "product_name": "Sugar"},
        {"_id": 0, "minimum_stock": 1, "target_stock": 1, "target_unit_price": 1, "max_unit_price": 1},
    )
    assert after_doc == before_doc


def test_kipps_short_endpoints_flow(client: TestClient):
    import time

    client.post(
        "/kipps/inventory/update",
        headers=AUTH_HEADERS,
        json={"phone": DEMO_PHONE, "product": "Sugar", "quantity": 4, "unit": "kg"},
    )

    t0 = time.monotonic()
    low_res = client.get(f"/kipps/inventory/low-stock?phone={DEMO_PHONE}", headers=AUTH_HEADERS)
    assert time.monotonic() - t0 < 5.0
    assert low_res.status_code == 200
    low_body = low_res.json()
    assert low_body["phone"] == DEMO_PHONE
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
    quotes_res = client.post(
        "/kipps/replenishment/quotes",
        headers=AUTH_HEADERS,
        json={"phone": DEMO_PHONE},
    )
    assert time.monotonic() - t1 < 5.0
    assert quotes_res.status_code == 200
    q_body = quotes_res.json()
    assert q_body["phone"] == DEMO_PHONE
    assert len(q_body["quotes"]) == 3
    assert sum(1 for q in q_body["quotes"] if q["negotiated"]) == 1
    assert "line_items" not in q_body["quotes"][0]
    assert q_body["recommended_total"] > 0

    t2 = time.monotonic()
    approve_res = client.post(
        "/kipps/orders/approve",
        headers=AUTH_HEADERS,
        json={"phone": DEMO_PHONE, "order_id": q_body["pending_order_id"], "decision": "APPROVE"},
    )
    assert time.monotonic() - t2 < 5.0
    assert approve_res.status_code == 200
    a_body = approve_res.json()
    assert a_body["phone"] == DEMO_PHONE
    assert a_body["approval_status"] == "APPROVED"
    assert a_body["order_status"] == "DISPATCHED"


def test_seed_does_not_overwrite_existing_data(client: TestClient):
    update_res = client.post(
        "/kipps/inventory/update",
        headers=AUTH_HEADERS,
        json={"phone": DEMO_PHONE, "product": "Sugar", "quantity": 4, "unit": "kg"},
    )
    assert update_res.status_code == 200

    # Simulate an app restart calling seed_demo_data() again
    seed_demo_data()

    db = get_database()
    sugar = db["inventory"].find_one({"shop_phone": DEMO_PHONE, "product_name": "Sugar"})
    assert sugar is not None
    assert sugar["current_stock"] == 4.0


def test_chat_page_serves_whatsapp_ui_without_token(client: TestClient):
    res = client.get("/chat")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    html = res.text
    assert "/kipps/shop/status" in html
    assert "/kipps/shop/register" in html
    assert "/kipps/products/add" in html
    assert "/kipps/inventory/update" in html
    assert "/kipps/inventory/low-stock" in html
    assert "/kipps/replenishment/quotes" in html
    assert "/kipps/orders/approve" in html
    assert "/kipps/orders/receive" in html
    assert "dukaansaathi-demo-token" not in html
    assert TOKEN not in html


def test_two_shops_registration_isolation_and_receive_flow(client: TestClient):
    shop_a = "+919900001111"
    shop_b = "+919900002222"

    # 1. Both start unregistered
    assert (
        client.post("/kipps/shop/status", headers=AUTH_HEADERS, json={"phone": shop_a})
        .json()["registered"]
        is False
    )
    assert (
        client.post("/kipps/shop/status", headers=AUTH_HEADERS, json={"phone": shop_b})
        .json()["registered"]
        is False
    )

    # 2. Register Shop A and Shop B
    reg_a = client.post(
        "/kipps/shop/register",
        headers=AUTH_HEADERS,
        json={
            "phone": shop_a,
            "shop_name": "Ramesh Kirana",
            "owner_name": "Ramesh",
            "city": "Jaipur",
            "budget_limit": 10000.0,
        },
    )
    assert reg_a.status_code == 200

    # Duplicate phone registration must fail with 409
    dup_reg = client.post(
        "/kipps/shop/register",
        headers=AUTH_HEADERS,
        json={
            "phone": shop_a,
            "shop_name": "Duplicate Shop",
            "owner_name": "Someone",
            "city": "Jaipur",
        },
    )
    assert dup_reg.status_code == 409

    reg_b = client.post(
        "/kipps/shop/register",
        headers=AUTH_HEADERS,
        json={
            "phone": shop_b,
            "shop_name": "Suresh Mart",
            "owner_name": "Suresh",
            "city": "Udaipur",
            "budget_limit": 15000.0,
        },
    )
    assert reg_b.status_code == 200

    status_a = client.post("/kipps/shop/status", headers=AUTH_HEADERS, json={"phone": shop_a})
    assert status_a.json()["registered"] is True
    assert status_a.json()["shop_name"] == "Ramesh Kirana"

    # 3. Add distinct products to Shop A and Shop B
    add_a = client.post(
        "/kipps/products/add",
        headers=AUTH_HEADERS,
        json={
            "phone": shop_a,
            "product": "Sugar",
            "quantity": 15,
            "unit": "kg",
            "minimum_stock": 10,
            "target_stock": 20,
            "target_unit_price": 39.0,
        },
    )
    assert add_a.status_code == 200

    add_b = client.post(
        "/kipps/products/add",
        headers=AUTH_HEADERS,
        json={
            "phone": shop_b,
            "product": "Tea",
            "quantity": 2,
            "unit": "pack",
            "minimum_stock": 5,
            "target_stock": 15,
            "target_unit_price": 110.0,
        },
    )
    assert add_b.status_code == 200

    # 4. Update Shop A Sugar -> 4 kg (low stock)
    upd_a = client.post(
        "/kipps/inventory/update",
        headers=AUTH_HEADERS,
        json={"phone": shop_a, "product": "Sugar", "quantity": 4, "unit": "kg"},
    )
    assert upd_a.status_code == 200
    assert upd_a.json()["low_stock_triggered"] == 1

    # 5. Strict isolation on low-stock checks
    low_a = client.get(f"/kipps/inventory/low-stock?phone={shop_a}", headers=AUTH_HEADERS)
    assert low_a.status_code == 200
    assert [p["product"] for p in low_a.json()["products"]] == ["Sugar"]

    low_b = client.get(f"/kipps/inventory/low-stock?phone={shop_b}", headers=AUTH_HEADERS)
    assert low_b.status_code == 200
    assert [p["product"] for p in low_b.json()["products"]] == ["Tea"]

    # Unregistered phone must return 404
    unreg = client.get("/kipps/inventory/low-stock?phone=+919900009999", headers=AUTH_HEADERS)
    assert unreg.status_code == 404

    # 6. Shop A gets quotes and stages order
    q_a = client.post(
        "/kipps/replenishment/quotes",
        headers=AUTH_HEADERS,
        json={"phone": shop_a},
    )
    assert q_a.status_code == 200
    order_a = q_a.json()["pending_order_id"]

    # Shop B cannot approve or receive Shop A's order
    cross_approve = client.post(
        "/kipps/orders/approve",
        headers=AUTH_HEADERS,
        json={"phone": shop_b, "order_id": order_a, "decision": "APPROVE"},
    )
    assert cross_approve.status_code == 404

    cross_receive = client.post(
        "/kipps/orders/receive",
        headers=AUTH_HEADERS,
        json={"phone": shop_b, "order_id": order_a},
    )
    assert cross_receive.status_code == 404

    # Cannot receive before approval
    early_receive = client.post(
        "/kipps/orders/receive",
        headers=AUTH_HEADERS,
        json={"phone": shop_a, "order_id": order_a},
    )
    assert early_receive.status_code == 400

    # 7. Shop A approves order -> stock MUST NOT increase yet
    app_a = client.post(
        "/kipps/orders/approve",
        headers=AUTH_HEADERS,
        json={"phone": shop_a, "order_id": order_a, "decision": "APPROVE"},
    )
    assert app_a.status_code == 200
    assert app_a.json()["approval_status"] == "APPROVED"

    db = get_database()
    sugar_after_approve = db["inventory"].find_one({"shop_phone": shop_a, "product_name": "Sugar"})
    assert sugar_after_approve["current_stock"] == 4.0

    # 8. Separate "received ORD-xxx" step increases stock from 4 -> 20
    rec_a = client.post(
        "/kipps/orders/receive",
        headers=AUTH_HEADERS,
        json={"phone": shop_a, "order_id": order_a},
    )
    assert rec_a.status_code == 200
    rec_body = rec_a.json()
    assert rec_body["order_status"] == "RECEIVED"
    assert rec_body["updated_items"][0]["product"] == "Sugar"
    assert rec_body["updated_items"][0]["added_quantity"] == 16.0
    assert rec_body["updated_items"][0]["new_stock"] == 20.0

    sugar_after_receive = db["inventory"].find_one({"shop_phone": shop_a, "product_name": "Sugar"})
    assert sugar_after_receive["current_stock"] == 20.0

    # Shop B's Tea stock must remain untouched
    tea_b = db["inventory"].find_one({"shop_phone": shop_b, "product_name": "Tea"})
    assert tea_b["current_stock"] == 2.0

    # Duplicate receive must fail with 409
    dup_rec = client.post(
        "/kipps/orders/receive",
        headers=AUTH_HEADERS,
        json={"phone": shop_a, "order_id": order_a},
    )
    assert dup_rec.status_code == 409
