"""Shop registration, status lookup, and product onboarding business logic."""

from fastapi import HTTPException, status
from pymongo.errors import DuplicateKeyError

from app.database import get_database
from app.schemas import (
    KippsProductAddRequest,
    KippsProductAddResponse,
    KippsShopRegisterRequest,
    KippsShopRegisterResponse,
    KippsShopStatusRequest,
    KippsShopStatusResponse,
    extract_phone_digits,
)
from app.services.common import log_conversation_event, resolve_shop, utc_now_iso


def get_shop_status(
    payload: KippsShopStatusRequest,
    db_name: str | None = None,
) -> KippsShopStatusResponse:
    """Check whether a phone number is registered in the shops collection."""
    db = get_database(db_name=db_name)
    digits = extract_phone_digits(payload.phone)
    shop = db["shops"].find_one(
        {"$or": [{"phone": payload.phone}, {"phone_digits": digits}]}
    )
    if shop is None:
        return KippsShopStatusResponse(registered=False, phone=payload.phone)

    product_count = db["inventory"].count_documents({"shop_phone": shop["phone"]})
    return KippsShopStatusResponse(
        registered=True,
        phone=shop["phone"],
        shop_name=shop["shop_name"],
        owner_name=shop.get("owner_name"),
        city=shop.get("city"),
        language=shop.get("language"),
        budget_limit=float(shop["budget_limit"]),
        product_count=product_count,
    )


def register_shop(
    payload: KippsShopRegisterRequest,
    db_name: str | None = None,
) -> KippsShopRegisterResponse:
    """Register a new shop using phone number as its unique identity."""
    db = get_database(db_name=db_name)
    now = utc_now_iso()
    digits = extract_phone_digits(payload.phone)

    if db["shops"].find_one({"$or": [{"phone": payload.phone}, {"phone_digits": digits}]}) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Shop with phone '{payload.phone}' is already registered.",
        )

    doc = {
        "phone": payload.phone,
        "phone_digits": digits,
        "store_id": payload.phone,
        "shop_name": payload.shop_name,
        "owner_name": payload.owner_name,
        "city": payload.city,
        "language": payload.language,
        "budget_limit": float(payload.budget_limit),
        "created_at": now,
    }
    try:
        db["shops"].insert_one(doc)
    except DuplicateKeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Shop with phone '{payload.phone}' is already registered.",
        ) from exc

    log_conversation_event(
        db,
        shop_phone=payload.phone,
        event_type="SHOP_REGISTERED",
        action=f"Registered shop {payload.shop_name}",
        status_label="SUCCESS",
        details=f"city={payload.city}, owner={payload.owner_name}",
    )

    return KippsShopRegisterResponse(
        phone=payload.phone,
        shop_name=payload.shop_name,
        owner_name=payload.owner_name,
        city=payload.city,
        language=payload.language,
        budget_limit=float(payload.budget_limit),
        message=f"Shop '{payload.shop_name}' registered successfully for {payload.phone}.",
    )


def add_shop_product(
    payload: KippsProductAddRequest,
    db_name: str | None = None,
) -> KippsProductAddResponse:
    """Add or set an initial product in inventory scoped strictly to the shop's phone."""
    db = get_database(db_name=db_name)
    shop = resolve_shop(db, phone=payload.phone)
    now = utc_now_iso()

    min_stock = payload.minimum_stock if payload.minimum_stock is not None else 5.0
    tgt_stock = (
        payload.target_stock
        if payload.target_stock is not None
        else max(min_stock * 2, payload.quantity)
    )
    target_price = payload.target_unit_price if payload.target_unit_price is not None else 50.0
    max_price = (
        payload.max_unit_price
        if payload.max_unit_price is not None
        else round(target_price * 1.15, 2)
    )

    product_lower = payload.product.lower()
    existing = db["inventory"].find_one(
        {"shop_phone": shop["phone"], "product_name_lower": product_lower}
    )

    if existing is None:
        db["inventory"].insert_one(
            {
                "shop_phone": shop["phone"],
                "store_id": shop.get("store_id", shop["phone"]),
                "product_name": payload.product,
                "product_name_lower": product_lower,
                "current_stock": float(payload.quantity),
                "minimum_stock": float(min_stock),
                "target_stock": float(tgt_stock),
                "unit": payload.unit,
                "target_unit_price": float(target_price),
                "max_unit_price": float(max_price),
                "updated_at": now,
            }
        )
        canonical_name = payload.product
    else:
        canonical_name = existing["product_name"]
        min_stock = (
            payload.minimum_stock
            if payload.minimum_stock is not None
            else float(existing["minimum_stock"])
        )
        tgt_stock = (
            payload.target_stock
            if payload.target_stock is not None
            else float(existing["target_stock"])
        )
        target_price = (
            payload.target_unit_price
            if payload.target_unit_price is not None
            else float(existing["target_unit_price"])
        )
        max_price = (
            payload.max_unit_price
            if payload.max_unit_price is not None
            else float(existing["max_unit_price"])
        )
        db["inventory"].update_one(
            {"_id": existing["_id"]},
            {
                "$set": {
                    "current_stock": float(payload.quantity),
                    "minimum_stock": float(min_stock),
                    "target_stock": float(tgt_stock),
                    "unit": payload.unit,
                    "target_unit_price": float(target_price),
                    "max_unit_price": float(max_price),
                    "updated_at": now,
                }
            },
        )

    log_conversation_event(
        db,
        shop_phone=shop["phone"],
        event_type="PRODUCT_ADDED",
        action=f"Added/updated product {canonical_name}",
        status_label="SUCCESS",
        details=f"qty={payload.quantity} {payload.unit}",
    )

    return KippsProductAddResponse(
        phone=shop["phone"],
        shop_name=shop["shop_name"],
        product=canonical_name,
        current_stock=float(payload.quantity),
        minimum_stock=float(min_stock),
        target_stock=float(tgt_stock),
        unit=payload.unit,
        target_unit_price=float(target_price),
        max_unit_price=float(max_price),
        is_low_stock=float(payload.quantity) < float(min_stock),
    )

