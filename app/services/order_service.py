"""Purchase order approval and rejection business logic."""

from fastapi import HTTPException, status

from app.database import db_session
from app.schemas import ApprovalDecision, OrderApprovalRequest, OrderApprovalResponse
from app.services.common import get_demo_store, log_automation_event, utc_now_iso


def approve_order(
    payload: OrderApprovalRequest,
    db_path: str | None = None,
    store_id: str | None = None,
) -> OrderApprovalResponse:
    """Validate and finalize shopkeeper approval or rejection of a pending purchase order."""
    now = utc_now_iso()

    with db_session(db_path) as conn:
        store = get_demo_store(conn, store_id)
        resolved_store_id = store["store_id"]

        order = conn.execute(
            """
            SELECT po.*, s.supplier_name
            FROM purchase_orders po
            JOIN suppliers s ON po.supplier_id = s.supplier_id
            WHERE po.order_id = ? AND po.store_id = ?
            """,
            (payload.order_id, resolved_store_id),
        ).fetchone()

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
        supplier_name = order["supplier_name"]
        total_amount = float(order["total_amount"])
        items_json = order["items_json"]

        if payload.quote_id and payload.quote_id != quote_id:
            alt_quote = conn.execute(
                """
                SELECT q.*, s.supplier_name
                FROM quotations q
                JOIN suppliers s ON q.supplier_id = s.supplier_id
                WHERE q.quote_id = ? AND q.replenishment_id = ? AND q.store_id = ?
                """,
                (payload.quote_id, order["replenishment_id"], resolved_store_id),
            ).fetchone()
            if alt_quote is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Quote '{payload.quote_id}' not found for replenishment '{order['replenishment_id']}'.",
                )
            quote_id = alt_quote["quote_id"]
            supplier_id = alt_quote["supplier_id"]
            supplier_name = alt_quote["supplier_name"]
            total_amount = float(alt_quote["total_landed_cost"])
            items_json = alt_quote["items_json"]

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

        conn.execute(
            """
            UPDATE purchase_orders
            SET quote_id = ?, supplier_id = ?, items_json = ?, total_amount = ?,
                approval_status = ?, order_status = ?, approver_note = ?, updated_at = ?
            WHERE order_id = ?
            """,
            (
                quote_id,
                supplier_id,
                items_json,
                total_amount,
                approval_status,
                order_status,
                payload.approver_note,
                now,
                payload.order_id,
            ),
        )

        log_automation_event(
            conn,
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

