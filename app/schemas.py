"""Pydantic request and response schemas for the DukaanSaathi AI MVP."""

import re
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, validator


def extract_phone_digits(raw: str) -> str:
    return re.sub(r"\D", "", raw)


def _clean_phone(raw: str) -> str:
    cleaned = re.sub(r"[\s\-()]+", "", raw.strip())
    digits = extract_phone_digits(cleaned)
    if len(digits) < 8:
        raise ValueError("phone must contain at least 8 digits")
    return cleaned


def _clean_non_empty(raw: str, field_name: str) -> str:
    cleaned = raw.strip()
    if not cleaned:
        raise ValueError(f"{field_name} cannot be blank")
    return cleaned


class UpdateMode(str, Enum):
    SET = "set"
    ADD = "add"
    SUBTRACT = "subtract"


class InventoryUpdateItem(BaseModel):
    product_name: str = Field(..., min_length=1, description="Product name, e.g. Sugar")
    quantity: float = Field(..., ge=0, description="Stock quantity")
    mode: UpdateMode = Field(default=UpdateMode.SET, description="set, add, or subtract")
    unit: Optional[str] = Field(default=None, description="Measurement unit")
    minimum_stock: Optional[float] = Field(default=None, ge=0)
    target_stock: Optional[float] = Field(default=None, ge=0)
    target_unit_price: Optional[float] = Field(default=None, gt=0)
    max_unit_price: Optional[float] = Field(default=None, gt=0)

    @validator("product_name")
    def strip_product_name(cls, v: str) -> str:
        return _clean_non_empty(v, "product_name")


class InventoryUpdateRequest(BaseModel):
    store_id: Optional[str] = Field(default=None, description="Optional demo store ID")
    items: List[InventoryUpdateItem]

    @validator("items")
    def items_non_empty(cls, v: List[InventoryUpdateItem]) -> List[InventoryUpdateItem]:
        if not v:
            raise ValueError("items must contain at least one item")
        return v


class UpdatedInventoryProduct(BaseModel):
    product_name: str
    previous_stock: Optional[float]
    current_stock: float
    minimum_stock: float
    target_stock: float
    unit: str
    is_low_stock: bool
    suggested_reorder: float


class InventoryUpdateResponse(BaseModel):
    success: bool = True
    store_id: str
    store_name: str
    updated_count: int
    low_stock_triggered: int
    items: List[UpdatedInventoryProduct]


class LowStockProduct(BaseModel):
    product_name: str
    current_stock: float
    minimum_stock: float
    target_stock: float
    unit: str
    suggested_reorder: float
    severity: str


class LowStockResponse(BaseModel):
    success: bool = True
    store_id: str
    store_name: str
    low_stock_count: int
    products: List[LowStockProduct]


class ReplenishmentItemInput(BaseModel):
    product_name: str = Field(..., min_length=1)
    quantity: float = Field(..., gt=0)

    @validator("product_name")
    def strip_name(cls, v: str) -> str:
        return _clean_non_empty(v, "product_name")


class ReplenishmentQuotesRequest(BaseModel):
    store_id: Optional[str] = None
    items: Optional[List[ReplenishmentItemInput]] = Field(
        default=None,
        description="Items to quote; if omitted, uses current low-stock products",
    )


class QuotedLineItem(BaseModel):
    product_name: str
    quantity: float
    unit: str
    target_unit_price: float
    initial_unit_price: float
    counteroffer_unit_price: Optional[float] = None
    final_unit_price: float
    line_total: float


class SupplierQuoteResponse(BaseModel):
    quote_id: str
    supplier_id: str
    supplier_name: str
    reliability_score: float
    delivery_days: int
    delivery_charge: float
    initial_subtotal: float
    final_subtotal: float
    total_landed_cost: float
    negotiated: bool
    negotiation_status: str
    counteroffer_total: Optional[float] = None
    negotiation_note: Optional[str] = None
    score: float
    is_recommended: bool
    line_items: List[QuotedLineItem]


class ReplenishmentQuotesResponse(BaseModel):
    success: bool = True
    store_id: str
    store_name: str
    replenishment_id: str
    pending_order_id: str
    recommended_quote_id: str
    recommended_supplier: str
    recommendation_reason: str
    quotes: List[SupplierQuoteResponse]


class ApprovalDecision(str, Enum):
    APPROVE = "APPROVE"
    REJECT = "REJECT"


class OrderApprovalRequest(BaseModel):
    order_id: str = Field(..., min_length=1)
    decision: ApprovalDecision
    quote_id: Optional[str] = Field(
        default=None,
        description="Optional alternate quote_id from the same replenishment batch",
    )
    approver_note: Optional[str] = None

    @validator("order_id")
    def strip_order_id(cls, v: str) -> str:
        return _clean_non_empty(v, "order_id")


class OrderApprovalResponse(BaseModel):
    success: bool = True
    order_id: str
    store_id: str
    store_name: str
    supplier_id: str
    supplier_name: str
    quote_id: str
    total_amount: float
    approval_status: str
    order_status: str
    approver_note: Optional[str] = None
    message: str


# --- Kipps multi-shop schemas (scoped by unique phone number) ---


class KippsShopStatusRequest(BaseModel):
    phone: str = Field(..., min_length=8)

    @validator("phone")
    def validate_phone(cls, v: str) -> str:
        return _clean_phone(v)


class KippsShopStatusResponse(BaseModel):
    registered: bool
    phone: str
    shop_name: Optional[str] = None
    owner_name: Optional[str] = None
    city: Optional[str] = None
    language: Optional[str] = None
    budget_limit: Optional[float] = None
    product_count: int = 0


class KippsShopRegisterRequest(BaseModel):
    phone: str = Field(..., min_length=8)
    shop_name: str = Field(..., min_length=1)
    owner_name: str = Field(..., min_length=1)
    city: str = Field(..., min_length=1)
    language: str = Field(default="Hinglish", min_length=1)
    budget_limit: float = Field(default=10000.0, gt=0)

    @validator("phone")
    def validate_phone(cls, v: str) -> str:
        return _clean_phone(v)

    @validator("shop_name", "owner_name", "city", "language")
    def validate_text(cls, v: str) -> str:
        return _clean_non_empty(v, "field")


class KippsShopRegisterResponse(BaseModel):
    success: bool = True
    phone: str
    shop_name: str
    owner_name: str
    city: str
    language: str
    budget_limit: float
    message: str


class KippsProductAddRequest(BaseModel):
    phone: str = Field(..., min_length=8)
    product: str = Field(..., min_length=1)
    quantity: float = Field(..., ge=0)
    unit: str = Field(..., min_length=1)
    minimum_stock: Optional[float] = Field(default=None, ge=0)
    target_stock: Optional[float] = Field(default=None, ge=0)
    target_unit_price: Optional[float] = Field(default=None, gt=0)
    max_unit_price: Optional[float] = Field(default=None, gt=0)

    @validator("phone")
    def validate_phone(cls, v: str) -> str:
        return _clean_phone(v)

    @validator("product", "unit")
    def validate_product_fields(cls, v: str) -> str:
        return _clean_non_empty(v, "field")


class KippsProductAddResponse(BaseModel):
    success: bool = True
    phone: str
    shop_name: str
    product: str
    current_stock: float
    minimum_stock: float
    target_stock: float
    unit: str
    target_unit_price: float
    max_unit_price: float
    is_low_stock: bool


class KippsInventoryUpdateRequest(BaseModel):
    phone: str = Field(..., min_length=8)
    product: str = Field(..., min_length=1, description="Product name, e.g. Sugar")
    quantity: float = Field(..., ge=0, description="New stock quantity")
    unit: str = Field(..., min_length=1, description="Measurement unit, e.g. kg")

    @validator("phone")
    def validate_phone(cls, v: str) -> str:
        return _clean_phone(v)

    @validator("product", "unit")
    def strip_non_empty(cls, v: str) -> str:
        return _clean_non_empty(v, "field")


class KippsLowStockItem(BaseModel):
    product: str
    current_stock: float
    minimum_stock: float
    unit: str
    suggested_reorder: float
    severity: str


class KippsLowStockResponse(BaseModel):
    phone: str
    shop_name: str
    low_stock_count: int
    products: List[KippsLowStockItem]


class KippsReplenishmentQuotesRequest(BaseModel):
    phone: str = Field(..., min_length=8)

    @validator("phone")
    def validate_phone(cls, v: str) -> str:
        return _clean_phone(v)


class KippsQuoteSummary(BaseModel):
    supplier_name: str
    total_landed_cost: float
    delivery_days: int
    negotiated: bool
    is_recommended: bool


class KippsReplenishmentQuotesResponse(BaseModel):
    phone: str
    shop_name: str
    pending_order_id: str
    recommended_supplier: str
    recommended_total: float
    recommendation_reason: str
    quotes: List[KippsQuoteSummary]


class KippsOrderApprovalRequest(BaseModel):
    phone: str = Field(..., min_length=8)
    order_id: str = Field(..., min_length=1)
    decision: ApprovalDecision

    @validator("phone")
    def validate_phone(cls, v: str) -> str:
        return _clean_phone(v)

    @validator("order_id")
    def strip_kipps_order_id(cls, v: str) -> str:
        return _clean_non_empty(v, "order_id")


class KippsOrderApprovalResponse(BaseModel):
    order_id: str
    phone: str
    shop_name: str
    supplier_name: str
    total_amount: float
    approval_status: str
    order_status: str
    message: str


class KippsOrderReceiveRequest(BaseModel):
    phone: str = Field(..., min_length=8)
    order_id: str = Field(..., min_length=1)

    @validator("phone")
    def validate_phone(cls, v: str) -> str:
        return _clean_phone(v)

    @validator("order_id")
    def strip_receive_order_id(cls, v: str) -> str:
        return _clean_non_empty(v, "order_id")


class KippsReceivedItem(BaseModel):
    product: str
    added_quantity: float
    new_stock: float
    unit: str


class KippsOrderReceiveResponse(BaseModel):
    order_id: str
    phone: str
    shop_name: str
    supplier_name: str
    order_status: str
    updated_items: List[KippsReceivedItem]
    message: str
