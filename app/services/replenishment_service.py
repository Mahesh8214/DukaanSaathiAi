"""Simulated 3-supplier quotation, 1-counteroffer negotiation, and scoring engine."""

import json
import sqlite3
import uuid
from typing import Any

from fastapi import HTTPException, status

from app.database import db_session
from app.schemas import (
    QuotedLineItem,
    ReplenishmentQuotesRequest,
    ReplenishmentQuotesResponse,
    SupplierQuoteResponse,
)
from app.services.common import get_demo_store, log_automation_event, utc_now_iso


def _load_requested_items(
    conn: sqlite3.Connection,
    store_id: str,
    payload: ReplenishmentQuotesRequest,
) -> list[dict[str, Any]]:
    """Resolve explicit replenishment items or auto-detect from low-stock inventory."""
    resolved: list[dict[str, Any]] = []

    if payload.items:
        for req_item in payload.items:
            product = conn.execute(
                """
                SELECT * FROM products
                WHERE store_id = ? AND LOWER(product_name) = LOWER(?)
                """,
                (store_id, req_item.product_name),
            ).fetchone()
            if product is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Product '{req_item.product_name}' not found in demo store inventory.",
                )
            resolved.append(
                {
                    "product_name": product["product_name"],
                    "quantity": float(req_item.quantity),
                    "unit": product["unit"],
                    "target_unit_price": float(product["target_unit_price"]),
                    "max_unit_price": float(product["max_unit_price"]),
                }
            )
        return resolved

    low_rows = conn.execute(
        """
        SELECT * FROM products
        WHERE store_id = ? AND current_stock < minimum_stock
        ORDER BY product_name ASC
        """,
        (store_id,),
    ).fetchall()

    for row in low_rows:
        qty = round(max(float(row["target_stock"]) - float(row["current_stock"]), 0.0), 2)
        if qty > 0:
            resolved.append(
                {
                    "product_name": row["product_name"],
                    "quantity": qty,
                    "unit": row["unit"],
                    "target_unit_price": float(row["target_unit_price"]),
                    "max_unit_price": float(row["max_unit_price"]),
                }
            )

    if not resolved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No low-stock items found and no items provided for replenishment.",
        )
    return resolved


def _pick_counteroffer_supplier_id(suppliers: list[sqlite3.Row]) -> str:
    """Select exactly one supplier to receive a counteroffer negotiation."""
    for supplier in suppliers:
        if int(supplier["accepts_counteroffer"]) == 1:
            return supplier["supplier_id"]
    return suppliers[0]["supplier_id"]


def _score_quotes(quotes: list[dict[str, Any]]) -> None:
    """Score supplier quotes using PRD weighted factors (45% cost, 25% reliability, 15% speed, 15% availability)."""
    min_cost = min(q["total_landed_cost"] for q in quotes)
    min_days = min(q["delivery_days"] for q in quotes)

    for q in quotes:
        cost_score = min_cost / q["total_landed_cost"] if q["total_landed_cost"] > 0 else 0.0
        reliability_score = q["reliability_score"]
        speed_score = min_days / q["delivery_days"] if q["delivery_days"] > 0 else 0.0
        availability_score = q["availability_ratio"]

        total_score = (
            0.45 * cost_score
            + 0.25 * reliability_score
            + 0.15 * speed_score
            + 0.15 * availability_score
        )
        q["score"] = round(total_score, 4)


def generate_replenishment_quotes(
    payload: ReplenishmentQuotesRequest,
    db_path: str | None = None,
) -> ReplenishmentQuotesResponse:
    """Simulate 3 supplier quotes, perform 1 counteroffer negotiation, score, and stage a pending order."""
    now = utc_now_iso()
    replenishment_id = f"REP-{uuid.uuid4().hex[:8].upper()}"
    pending_order_id = f"ORD-{uuid.uuid4().hex[:8].upper()}"

    with db_session(db_path) as conn:
        store = get_demo_store(conn, payload.store_id)
        store_id = store["store_id"]

        items = _load_requested_items(conn, store_id, payload)
        suppliers = conn.execute(
            """
            SELECT * FROM suppliers
            WHERE authorized = 1
            ORDER BY reliability_score DESC, supplier_id ASC
            LIMIT 3
            """
        ).fetchall()

        if len(suppliers) < 3:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="At least 3 authorized suppliers are required in the database.",
            )

        conn.execute(
            """
            INSERT INTO replenishment_requests (replenishment_id, store_id, items_json, status, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (replenishment_id, store_id, json.dumps(items), "QUOTED", now),
        )

        negotiated_supplier_id = _pick_counteroffer_supplier_id(suppliers)
        built_quotes: list[dict[str, Any]] = []

        for sup in suppliers:
            quote_id = f"QTE-{uuid.uuid4().hex[:8].upper()}"
            sup_id = sup["supplier_id"]
            multiplier = float(sup["pricing_multiplier"])
            is_counter_target = sup_id == negotiated_supplier_id

            line_items: list[QuotedLineItem] = []
            initial_subtotal = 0.0
            final_subtotal = 0.0
            counteroffer_total = 0.0

            for item in items:
                target_price = item["target_unit_price"]
                qty = item["quantity"]
                initial_unit = round(target_price * multiplier, 2)
                initial_subtotal += initial_unit * qty

                if is_counter_target and initial_unit > target_price:
                    counter_unit = round(target_price, 2)
                    # Single counteroffer cycle: supplier meets halfway between counteroffer and initial quote
                    final_unit = round((initial_unit + counter_unit) / 2.0, 2)
                    counteroffer_total += counter_unit * qty
                else:
                    counter_unit = None
                    final_unit = initial_unit

                line_total = round(final_unit * qty, 2)
                final_subtotal += line_total

                line_items.append(
                    QuotedLineItem(
                        product_name=item["product_name"],
                        quantity=qty,
                        unit=item["unit"],
                        target_unit_price=target_price,
                        initial_unit_price=initial_unit,
                        counteroffer_unit_price=counter_unit,
                        final_unit_price=final_unit,
                        line_total=line_total,
                    )
                )

            initial_subtotal = round(initial_subtotal, 2)
            final_subtotal = round(final_subtotal, 2)
            delivery_charge = float(sup["delivery_charge"])
            total_landed = round(final_subtotal + delivery_charge, 2)

            if is_counter_target:
                savings = round(initial_subtotal - final_subtotal, 2)
                negotiation_status = "COUNTER_ACCEPTED"
                negotiation_note = (
                    f"Sent 1 counteroffer at INR {round(counteroffer_total, 2)}; "
                    f"supplier revised subtotal from INR {initial_subtotal} to INR {final_subtotal} "
                    f"(saved INR {savings})."
                )
                counter_val = round(counteroffer_total, 2)
            else:
                negotiation_status = "INITIAL_QUOTE_ONLY"
                negotiation_note = "No counteroffer sent; initial quotation retained."
                counter_val = None

            built_quotes.append(
                {
                    "quote_id": quote_id,
                    "supplier_id": sup_id,
                    "supplier_name": sup["supplier_name"],
                    "reliability_score": float(sup["reliability_score"]),
                    "delivery_days": int(sup["delivery_days"]),
                    "delivery_charge": delivery_charge,
                    "initial_subtotal": initial_subtotal,
                    "final_subtotal": final_subtotal,
                    "total_landed_cost": total_landed,
                    "availability_ratio": 1.0,
                    "negotiated": is_counter_target,
                    "negotiation_status": negotiation_status,
                    "counteroffer_total": counter_val,
                    "negotiation_note": negotiation_note,
                    "line_items": line_items,
                }
            )

        _score_quotes(built_quotes)
        best_quote = max(built_quotes, key=lambda q: q["score"])
        for q in built_quotes:
            q["is_recommended"] = q["quote_id"] == best_quote["quote_id"]

            conn.execute(
                """
                INSERT INTO quotations (
                    quote_id, replenishment_id, store_id, supplier_id, items_json,
                    initial_subtotal, final_subtotal, delivery_charge, total_landed_cost,
                    delivery_days, availability_ratio, score, negotiated,
                    counteroffer_total, negotiation_status, negotiation_note,
                    is_recommended, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    q["quote_id"],
                    replenishment_id,
                    store_id,
                    q["supplier_id"],
                    json.dumps([
                        li.model_dump() if hasattr(li, "model_dump") else li.dict()
                        for li in q["line_items"]
                    ]),
                    q["initial_subtotal"],
                    q["final_subtotal"],
                    q["delivery_charge"],
                    q["total_landed_cost"],
                    q["delivery_days"],
                    q["availability_ratio"],
                    q["score"],
                    1 if q["negotiated"] else 0,
                    q["counteroffer_total"],
                    q["negotiation_status"],
                    q["negotiation_note"],
                    1 if q["is_recommended"] else 0,
                    now,
                ),
            )

        conn.execute(
            """
            INSERT INTO purchase_orders (
                order_id, store_id, replenishment_id, quote_id, supplier_id,
                items_json, total_amount, approval_status, order_status,
                approver_note, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                pending_order_id,
                store_id,
                replenishment_id,
                best_quote["quote_id"],
                best_quote["supplier_id"],
                json.dumps([
                    li.model_dump() if hasattr(li, "model_dump") else li.dict()
                    for li in best_quote["line_items"]
                ]),
                best_quote["total_landed_cost"],
                "PENDING",
                "AWAITING_APPROVAL",
                None,
                now,
                now,
            ),
        )

        log_automation_event(
            conn,
            store_id=store_id,
            event_type="REPLENISHMENT_QUOTES",
            action=f"Collected 3 supplier quotes and ran 1 counteroffer ({replenishment_id})",
            status_label="SUCCESS",
            details=f"recommended={best_quote['supplier_name']}, pending_order_id={pending_order_id}",
        )

    reason = (
        f"Recommended {best_quote['supplier_name']} (score {best_quote['score']}) "
        f"with total landed cost INR {best_quote['total_landed_cost']}, "
        f"reliability {int(best_quote['reliability_score'] * 100)}%, "
        f"and {best_quote['delivery_days']}-day delivery."
    )

    quote_models = [SupplierQuoteResponse(**{k: v for k, v in q.items() if k != "availability_ratio"}) for q in built_quotes]
    quote_models.sort(key=lambda q: q.score, reverse=True)

    return ReplenishmentQuotesResponse(
        store_id=store["store_id"],
        store_name=store["store_name"],
        replenishment_id=replenishment_id,
        pending_order_id=pending_order_id,
        recommended_quote_id=best_quote["quote_id"],
        recommended_supplier=best_quote["supplier_name"],
        recommendation_reason=reason,
        quotes=quote_models,
    )

