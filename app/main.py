"""FastAPI application entrypoint for DukaanSaathi AI MVP."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import Body, Depends, FastAPI, Query
from fastapi.responses import HTMLResponse

from app.auth import verify_bearer_token
from app.config import get_settings
from app.schemas import (
    InventoryUpdateItem,
    InventoryUpdateRequest,
    InventoryUpdateResponse,
    KippsInventoryUpdateRequest,
    KippsLowStockItem,
    KippsLowStockResponse,
    KippsOrderApprovalRequest,
    KippsOrderApprovalResponse,
    KippsQuoteSummary,
    KippsReplenishmentQuotesResponse,
    LowStockResponse,
    OrderApprovalRequest,
    OrderApprovalResponse,
    ReplenishmentQuotesRequest,
    ReplenishmentQuotesResponse,
    UpdateMode,
)
from app.database import close_clients
from app.seed import seed_demo_data
from app.services.inventory_service import get_low_stock_products, update_inventory
from app.services.order_service import approve_order
from app.services.replenishment_service import generate_replenishment_quotes


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Ensure MongoDB indexes exist and seed demo data only if empty."""
    seed_demo_data()
    yield
    close_clients()


settings = get_settings()
app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Simple MVP backend for DukaanSaathi AI with FastAPI, MongoDB Atlas, and Bearer auth.",
    lifespan=lifespan,
    swagger_ui_parameters={"persistAuthorization": True},
)


CHAT_HTML_PATH = Path(__file__).resolve().parent / "static" / "chat.html"


@app.get("/", tags=["Health"])
def root() -> dict[str, object]:
    """Root overview with Swagger docs and available MVP endpoints."""
    cfg = get_settings()
    return {
        "app": cfg.app_name,
        "store_id": cfg.demo_store_id,
        "store_name": cfg.demo_store_name,
        "docs_url": "/docs",
        "chat_url": "/chat",
        "health_url": "/health",
        "endpoints": [
            "GET /chat",
            "POST /inventory/update",
            "GET /inventory/low-stock",
            "POST /replenishment/quotes",
            "POST /orders/approve",
            "POST /kipps/inventory/update",
            "GET /kipps/inventory/low-stock",
            "POST /kipps/replenishment/quotes",
            "POST /kipps/orders/approve",
        ],
    }


@app.get("/chat", response_class=HTMLResponse, tags=["Chat"])
def chat_page() -> HTMLResponse:
    """Serve the WhatsApp-style keyword-matching chat UI."""
    return HTMLResponse(content=CHAT_HTML_PATH.read_text(encoding="utf-8"))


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


@app.get(
    "/kipps/inventory/low-stock",
    response_model=KippsLowStockResponse,
    tags=["Kipps"],
    dependencies=[Depends(verify_bearer_token)],
)
def api_kipps_low_stock() -> KippsLowStockResponse:
    """Short low-stock summary for Kipps.AI API Functions."""
    res = get_low_stock_products(store_id="STORE-001")
    return KippsLowStockResponse(
        store_id=res.store_id,
        low_stock_count=res.low_stock_count,
        products=[
            KippsLowStockItem(
                product=p.product_name,
                current_stock=p.current_stock,
                minimum_stock=p.minimum_stock,
                unit=p.unit,
                suggested_reorder=p.suggested_reorder,
                severity=p.severity,
            )
            for p in res.products
        ],
    )


@app.post(
    "/kipps/replenishment/quotes",
    response_model=KippsReplenishmentQuotesResponse,
    tags=["Kipps"],
    dependencies=[Depends(verify_bearer_token)],
)
def api_kipps_replenishment_quotes() -> KippsReplenishmentQuotesResponse:
    """Short 3-supplier quote + counteroffer summary (no request body) for Kipps.AI."""
    res = generate_replenishment_quotes(
        ReplenishmentQuotesRequest(store_id="STORE-001", items=None)
    )
    recommended = next(q for q in res.quotes if q.is_recommended)
    return KippsReplenishmentQuotesResponse(
        store_id=res.store_id,
        pending_order_id=res.pending_order_id,
        recommended_supplier=res.recommended_supplier,
        recommended_total=recommended.total_landed_cost,
        recommendation_reason=res.recommendation_reason,
        quotes=[
            KippsQuoteSummary(
                supplier_name=q.supplier_name,
                total_landed_cost=q.total_landed_cost,
                delivery_days=q.delivery_days,
                negotiated=q.negotiated,
                is_recommended=q.is_recommended,
            )
            for q in res.quotes
        ],
    )


@app.post(
    "/kipps/orders/approve",
    response_model=KippsOrderApprovalResponse,
    tags=["Kipps"],
    dependencies=[Depends(verify_bearer_token)],
)
def api_kipps_approve_order(
    payload: KippsOrderApprovalRequest,
) -> KippsOrderApprovalResponse:
    """Short order approval endpoint for Kipps.AI API Functions."""
    res = approve_order(
        OrderApprovalRequest(order_id=payload.order_id, decision=payload.decision),
        store_id="STORE-001",
    )
    return KippsOrderApprovalResponse(
        order_id=res.order_id,
        store_id=res.store_id,
        supplier_name=res.supplier_name,
        total_amount=res.total_amount,
        approval_status=res.approval_status,
        order_status=res.order_status,
        message=res.message,
    )

