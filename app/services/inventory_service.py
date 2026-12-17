"""Inventory update and low-stock detection business logic backed by MongoDB."""

from fastapi import HTTPException, status

from app.database import get_database
from app.schemas import (
    InventoryUpdateRequest,
    InventoryUpdateResponse,
    LowStockProduct,
    LowStockResponse,
    UpdatedInventoryProduct,
    UpdateMode,
)
from app.services.common import get_demo_store, log_automation_event, utc_now_iso


def _compute_new_stock(previous: float, quantity: float, mode: UpdateMode) -> float:
    if mode == UpdateMode.SET:
        return quantity
    if mode == UpdateMode.ADD:
        return previous + quantity
    updated = previous - quantity
    if updated < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Stock cannot become negative (current={previous}, subtract={quantity}).",
        )
    return updated


def update_inventory(
    payload: InventoryUpdateRequest,
    db_name: str | None = None,
) -> InventoryUpdateResponse:
    """Update or insert products for the demo store and flag low-stock items."""
    now = utc_now_iso()
    updated_items: list[UpdatedInventoryProduct] = []
    low_stock_triggered = 0

    db = get_database(db_name=db_name)
    store = get_demo_store(db, payload.store_id)
    store_id = store["store_id"]
    products_col = db["products"]

    for item in payload.items:
        existing = products_col.find_one(
            {
                "store_id": store_id,
                "product_name_lower": item.product_name.lower(),
            }
        )

        if existing is None:
            if item.mode == UpdateMode.SUBTRACT:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Product '{item.product_name}' not found for subtraction.",
                )
            min_stock = item.minimum_stock if item.minimum_stock is not None else 5.0
            tgt_stock = (
                item.target_stock
                if item.target_stock is not None
                else max(min_stock * 2, item.quantity)
            )
            unit = item.unit or "unit"
            target_price = item.target_unit_price or 50.0
            max_price = item.max_unit_price or round(target_price * 1.15, 2)
            new_stock = item.quantity
            previous_stock = None
            canonical_name = item.product_name

            products_col.insert_one(
                {
                    "store_id": store_id,
                    "product_name": canonical_name,
                    "product_name_lower": canonical_name.lower(),
                    "current_stock": new_stock,
                    "minimum_stock": min_stock,
                    "target_stock": tgt_stock,
                    "unit": unit,
                    "target_unit_price": target_price,
                    "max_unit_price": max_price,
                    "updated_at": now,
                }
            )
        else:
            previous_stock = float(existing["current_stock"])
            new_stock = _compute_new_stock(previous_stock, item.quantity, item.mode)
            min_stock = (
                item.minimum_stock
                if item.minimum_stock is not None
                else float(existing["minimum_stock"])
            )
            tgt_stock = (
                item.target_stock
                if item.target_stock is not None
                else float(existing["target_stock"])
            )
            unit = item.unit or existing["unit"]
            canonical_name = existing["product_name"]

            products_col.update_one(
                {"_id": existing["_id"]},
                {
                    "$set": {
                        "current_stock": new_stock,
                        "minimum_stock": min_stock,
                        "target_stock": tgt_stock,
                        "unit": unit,
                        "updated_at": now,
                    }
                },
            )

        is_low = new_stock < min_stock
        if is_low:
            low_stock_triggered += 1
        suggested_reorder = round(max(tgt_stock - new_stock, 0.0), 2) if is_low else 0.0

        updated_items.append(
            UpdatedInventoryProduct(
                product_name=canonical_name,
                previous_stock=previous_stock,
                current_stock=new_stock,
                minimum_stock=min_stock,
                target_stock=tgt_stock,
                unit=unit,
                is_low_stock=is_low,
                suggested_reorder=suggested_reorder,
            )
        )

    log_automation_event(
        db,
        store_id=store_id,
        event_type="INVENTORY_UPDATE",
        action=f"Updated {len(updated_items)} inventory item(s)",
        status_label="SUCCESS",
        details=f"low_stock_triggered={low_stock_triggered}",
    )

    return InventoryUpdateResponse(
        store_id=store["store_id"],
        store_name=store["store_name"],
        updated_count=len(updated_items),
        low_stock_triggered=low_stock_triggered,
        items=updated_items,
    )


def get_low_stock_products(
    store_id: str | None = None,
    db_name: str | None = None,
) -> LowStockResponse:
    """Detect all products below their minimum stock threshold for the demo store."""
    db = get_database(db_name=db_name)
    store = get_demo_store(db, store_id)
    rows = list(
        db["products"].find(
            {
                "store_id": store["store_id"],
                "$expr": {"$lt": ["$current_stock", "$minimum_stock"]},
            }
        )
    )
    rows.sort(
        key=lambda r: (
            -(float(r["minimum_stock"]) - float(r["current_stock"])),
            str(r["product_name"]),
        )
    )

    products: list[LowStockProduct] = []
    for row in rows:
        current = float(row["current_stock"])
        minimum = float(row["minimum_stock"])
        target = float(row["target_stock"])
        suggested = round(max(target - current, 0.0), 2)
        severity = "CRITICAL" if current <= minimum * 0.3 else "LOW"
        products.append(
            LowStockProduct(
                product_name=row["product_name"],
                current_stock=current,
                minimum_stock=minimum,
                target_stock=target,
                unit=row["unit"],
                suggested_reorder=suggested,
                severity=severity,
            )
        )

    log_automation_event(
        db,
        store_id=store["store_id"],
        event_type="LOW_STOCK_CHECK",
        action="Evaluated inventory thresholds",
        status_label="SUCCESS",
        details=f"low_stock_count={len(products)}",
    )

    return LowStockResponse(
        store_id=store["store_id"],
        store_name=store["store_name"],
        low_stock_count=len(products),
        products=products,
    )
