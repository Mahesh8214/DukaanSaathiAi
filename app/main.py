"""FastAPI application entrypoint for DukaanSaathi AI MVP."""

from contextlib import asynccontextmanager
from typing import Optional

from fastapi import Body, Depends, FastAPI, Query

from app.auth import verify_bearer_token
from app.config import get_settings
from app.schemas import (
    InventoryUpdateItem,
    InventoryUpdateRequest,
    InventoryUpdateResponse,
    KippsInventoryUpdateRequest,
    LowStockResponse,
    OrderApprovalRequest,
    OrderApprovalResponse,
    ReplenishmentQuotesRequest,
    ReplenishmentQuotesResponse,
    UpdateMode,
)
from app.seed import seed_demo_data
from app.services.inventory_service import get_low_stock_products, update_inventory
from app.services.order_service import approve_order
from app.services.replenishment_service import generate_replenishment_quotes


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Ensure SQLite schema and demo store sample data exist on startup."""
    seed_demo_data()
    yield


settings = get_settings()
app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Simple MVP backend for DukaanSaathi AI with FastAPI, SQLite, and Bearer auth.",
    lifespan=lifespan,
)


@app.get("/", tags=["Health"])
def root() -> dict[str, object]:
    """Root overview with Swagger docs and available MVP endpoints."""
    cfg = get_settings()
    return {
        "app": cfg.app_name,
        "store_id": cfg.demo_store_id,
        "store_name": cfg.demo_store_name,
        "docs_url": "/docs",
        "health_url": "/health",
        "endpoints": [
            "POST /inventory/update",
            "POST /kipps/inventory/update",
            "GET /inventory/low-stock",
            "POST /replenishment/quotes",
            "POST /orders/approve",
        ],
    }


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """Simple public liveness check."""
    return {"status": "ok", "store_id": get_settings().demo_store_id}


@app.post(
    "/inventory/update",
    response_model=InventoryUpdateResponse,
    tags=["Inventory"],
    dependencies=[Depends(verify_bearer_token)],
)
def api_update_inventory(payload: InventoryUpdateRequest) -> InventoryUpdateResponse:
    """Update inventory levels for the demo store."""
    return update_inventory(payload)


@app.post(
    "/kipps/inventory/update",
    response_model=InventoryUpdateResponse,
    tags=["Kipps"],
    dependencies=[Depends(verify_bearer_token)],
)
def api_kipps_update_inventory(payload: KippsInventoryUpdateRequest) -> InventoryUpdateResponse:
    """Flat-payload inventory update endpoint for Kipps.AI API Functions."""
    mapped = InventoryUpdateRequest(
        store_id="STORE-001",
        items=[
            InventoryUpdateItem(
                product_name=payload.product,
                quantity=payload.quantity,
                mode=UpdateMode.SET,
                unit=payload.unit,
            )
        ],
    )
    return update_inventory(mapped)


@app.get(
    "/inventory/low-stock",
    response_model=LowStockResponse,
    tags=["Inventory"],
    dependencies=[Depends(verify_bearer_token)],
)
def api_get_low_stock(
    store_id: Optional[str] = Query(default=None, description="Optional demo store ID"),
) -> LowStockResponse:
    """List products whose current stock is below minimum stock."""
    return get_low_stock_products(store_id=store_id)


@app.post(
    "/replenishment/quotes",
    response_model=ReplenishmentQuotesResponse,
    tags=["Replenishment"],
    dependencies=[Depends(verify_bearer_token)],
)
def api_replenishment_quotes(
    payload: Optional[ReplenishmentQuotesRequest] = Body(default=None),
) -> ReplenishmentQuotesResponse:
    """Simulate 3 supplier quotes, run 1 counteroffer negotiation, and stage a pending order."""
    return generate_replenishment_quotes(payload or ReplenishmentQuotesRequest())


@app.post(
    "/orders/approve",
    response_model=OrderApprovalResponse,
    tags=["Orders"],
    dependencies=[Depends(verify_bearer_token)],
)
def api_approve_order(payload: OrderApprovalRequest) -> OrderApprovalResponse:
    """Approve or reject a staged purchase order."""
    return approve_order(payload)

