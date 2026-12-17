"""Purchase order approval, rejection, and delivery receipt logic backed by MongoDB."""

from fastapi import HTTPException, status

from app.database import get_database
from app.schemas import (
    ApprovalDecision,
    KippsOrderReceiveRequest,
    KippsOrderReceiveResponse,
    KippsReceivedItem,
    OrderApprovalRequest,
    OrderApprovalResponse,
)
from app.services.common import log_conversation_event, resolve_shop, utc_now_iso


def approve_order(
    payload: OrderApprovalRequest,
    db_name: str | None = None,
    store_id: str | None = None,
    phone: str | None = None,
) -> OrderApprovalResponse:
    """Validate and finalize approval or rejection without changing inventory stock."""
    now = utc_now_iso()

    db = get_database(db_name=db_name)
    shop = resolve_shop(db, phone=phone, store_id=store_id)
    shop_phone = shop["phone"]
    shop_store_id = shop.get("store_id", shop_phone)

    order = db["purchase_orders"].find_one(
        {"order_id": payload.order_id, "shop_phone": shop_phone}
    )
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Purchase order '{payload.order_id}' not found for this shop.",
        )

    if order["approval_status"] != "PENDING":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Order '{payload.order_id}' has already been {order['approval_status']}.",
        )

    quote_id = order["quote_id"]
    supplier_id = order["supplier_id"]
    supplier_name = order.get("supplier_name")
    if not supplier_name:
        sup_doc = db["suppliers"].find_one({"supplier_id": supplier_id})
        supplier_name = sup_doc["supplier_name"] if sup_doc else supplier_id
    total_amount = float(order["total_amount"])
    order_items = order.get("items", [])

    if payload.quote_id and payload.quote_id != quote_id:
        alt_quote = db["quotations"].find_one(
            {
                "quote_id": payload.quote_id,
                "replenishment_id": order["replenishment_id"],
                "shop_phone": shop_phone,
            }
        )
        if alt_quote is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Quote '{payload.quote_id}' not found for replenishment '{order['replenishment_id']}'.",
            )
        quote_id = alt_quote["quote_id"]
        supplier_id = alt_quote["supplier_id"]
        supplier_name = alt_quote.get("supplier_name")
        if not supplier_name:
            sup_doc = db["suppliers"].find_one({"supplier_id": supplier_id})
            supplier_name = sup_doc["supplier_name"] if sup_doc else supplier_id
        total_amount = float(alt_quote["total_landed_cost"])
        order_items = alt_quote.get("items", [])

    if payload.decision == ApprovalDecision.APPROVE:
        budget_limit = float(shop["budget_limit"])
        if total_amount > budget_limit:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Order amount INR {total_amount} exceeds shop budget limit "
                    f"INR {budget_limit}."
                ),
            )
        approval_status = "APPROVED"
        order_status = "DISPATCHED"
        message = f"Purchase order {payload.order_id} approved and dispatched to {supplier_name}."
    else:
        approval_status = "REJECTED"
        order_status = "CANCELLED"
        message = f"Purchase order {payload.order_id} rejected; no purchase commitment made."

    db["purchase_orders"].update_one(
        {"_id": order["_id"]},
        {
            "$set": {
                "quote_id": quote_id,
                "supplier_id": supplier_id,
                "supplier_name": supplier_name,
                "items": order_items,
                "total_amount": total_amount,
                "approval_status": approval_status,
                "order_status": order_status,
                "approver_note": payload.approver_note,
                "updated_at": now,
            }
        },
    )

    log_conversation_event(
        db,
        shop_phone=shop_phone,
        event_type="ORDER_APPROVAL",
        action=f"Order {payload.order_id} {approval_status}",
        status_label="SUCCESS",
        details=f"supplier={supplier_name}, amount={total_amount}",
    )

    return OrderApprovalResponse(
        order_id=payload.order_id,
        store_id=shop_store_id,
        store_name=shop["shop_name"],
        supplier_id=supplier_id,
        supplier_name=supplier_name,
        quote_id=quote_id,
        total_amount=total_amount,
        approval_status=approval_status,
        order_status=order_status,
        approver_note=payload.approver_note,
        message=message,
    )


def receive_order(
    payload: KippsOrderReceiveRequest,
    db_name: str | None = None,
) -> KippsOrderReceiveResponse:
    """Confirm delivery receipt for an approved order and increment that shop's inventory."""
    now = utc_now_iso()
    db = get_database(db_name=db_name)
    shop = resolve_shop(db, phone=payload.phone)
    shop_phone = shop["phone"]

    order = db["purchase_orders"].find_one(
        {"order_id": payload.order_id, "shop_phone": shop_phone}
    )
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Purchase order '{payload.order_id}' not found for phone '{shop_phone}'.",
        )

    if order["order_status"] == "RECEIVED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Order '{payload.order_id}' has already been marked as received.",
        )

    if order["approval_status"] != "APPROVED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Order '{payload.order_id}' cannot be received because its approval status is "
                f"{order['approval_status']}."
            ),
        )

    updated_items: list[KippsReceivedItem] = []
    inventory_col = db["inventory"]
    for item in order.get("items", []):
        name = item["product_name"]
        qty = float(item["quantity"])
        unit = item["unit"]
        product = inventory_col.find_one(
            {"shop_phone": shop_phone, "product_name_lower": name.lower()}
        )
        if product is None:
            new_stock = qty
            inventory_col.insert_one(
                {
                    "shop_phone": shop_phone,
                    "store_id": shop.get("store_id", shop_phone),
                    "product_name": name,
                    "product_name_lower": name.lower(),
                    "current_stock": new_stock,
                    "minimum_stock": 5.0,
                    "target_stock": max(10.0, new_stock),
                    "unit": unit,
                    "target_unit_price": float(item.get("target_unit_price", 50.0)),
                    "max_unit_price": float(item.get("target_unit_price", 50.0)) * 1.15,
                    "updated_at": now,
                }
            )
        else:
            new_stock = round(float(product["current_stock"]) + qty, 4)
            inventory_col.update_one(
                {"_id": product["_id"]},
                {"$set": {"current_stock": new_stock, "updated_at": now}},
            )

        updated_items.append(
            KippsReceivedItem(
                product=name,
                added_quantity=qty,
                new_stock=new_stock,
                unit=unit,
            )
        )

    db["purchase_orders"].update_one(
        {"_id": order["_id"]},
        {"$set": {"order_status": "RECEIVED", "received_at": now, "updated_at": now}},
    )

    supplier_name = order.get("supplier_name", order["supplier_id"])
    log_conversation_event(
        db,
        shop_phone=shop_phone,
        event_type="ORDER_RECEIVED",
        action=f"Received order {payload.order_id}",
        status_label="SUCCESS",
        details=f"items_updated={len(updated_items)}",
    )

    return KippsOrderReceiveResponse(
        order_id=payload.order_id,
        phone=shop_phone,
        shop_name=shop["shop_name"],
        supplier_name=supplier_name,
        order_status="RECEIVED",
        updated_items=updated_items,
        message=f"Order {payload.order_id} received from {supplier_name}; inventory updated.",
    )
