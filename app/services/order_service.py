"""Purchase order approval and rejection business logic backed by MongoDB."""

from fastapi import HTTPException, status

from app.database import get_database
from app.schemas import ApprovalDecision, OrderApprovalRequest, OrderApprovalResponse
from app.services.common import get_demo_store, log_automation_event, utc_now_iso


def approve_order(
    payload: OrderApprovalRequest,
    db_name: str | None = None,
    store_id: str | None = None,
) -> OrderApprovalResponse:
    """Validate and finalize shopkeeper approval or rejection of a pending purchase order."""
    now = utc_now_iso()

    db = get_database(db_name=db_name)
    store = get_demo_store(db, store_id)
    resolved_store_id = store["store_id"]

    order = db["purchase_orders"].find_one(
        {"order_id": payload.order_id, "store_id": resolved_store_id}
    )
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Purchase order '{payload.order_id}' not found for demo store '{resolved_store_id}'.",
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
                "store_id": resolved_store_id,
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
        budget_limit = float(store["budget_limit"])
        if total_amount > budget_limit:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Order amount INR {total_amount} exceeds store budget limit "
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

    log_automation_event(
        db,
        store_id=resolved_store_id,
        event_type="ORDER_APPROVAL",
        action=f"Order {payload.order_id} {approval_status}",
        status_label="SUCCESS",
        details=f"supplier={supplier_name}, amount={total_amount}",
    )

    return OrderApprovalResponse(
        order_id=payload.order_id,
        store_id=store["store_id"],
        store_name=store["store_name"],
        supplier_id=supplier_id,
        supplier_name=supplier_name,
        quote_id=quote_id,
        total_amount=total_amount,
        approval_status=approval_status,
        order_status=order_status,
        approver_note=payload.approver_note,
        message=message,
    )
