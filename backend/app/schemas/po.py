from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


class VendorBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    code: str = Field(..., min_length=1, max_length=64)
    tax_id: Optional[str] = None
    address: Optional[str] = None
    email: Optional[str] = None
    default_currency: str = "USD"


class VendorCreate(VendorBase):
    pass


class VendorOut(VendorBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime


class PurchaseOrderItemCreate(BaseModel):
    sku: Optional[str] = None
    description: str = Field(..., min_length=1, max_length=500)
    ordered_quantity: Decimal = Field(..., gt=0)
    unit_price: Decimal = Field(..., ge=0)
    tax_rate: Decimal = Field(default=Decimal("0.0000"), ge=0)
    discount_amount: Decimal = Field(default=Decimal("0.0000"), ge=0)


class PurchaseOrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sku: Optional[str]
    description: str
    ordered_quantity: Decimal
    unit_price: Decimal
    tax_rate: Decimal
    discount_amount: Decimal
    line_total: Decimal


class PurchaseOrderCreate(BaseModel):
    po_number: str = Field(..., min_length=1, max_length=100)
    vendor_id: Optional[int] = None
    vendor_name: Optional[str] = None
    vendor_code: Optional[str] = None
    po_date: str = Field(..., min_length=4, max_length=32)
    currency: str = Field(default="USD", min_length=3, max_length=10)
    tax_rate: Decimal = Field(default=Decimal("0.0000"), ge=0)
    discount_amount: Decimal = Field(default=Decimal("0.0000"), ge=0)
    status: str = "OPEN"
    notes: Optional[str] = None
    items: List[PurchaseOrderItemCreate] = Field(..., min_length=1)


class PurchaseOrderUpdate(BaseModel):
    po_number: Optional[str] = None
    vendor_id: Optional[int] = None
    po_date: Optional[str] = None
    currency: Optional[str] = None
    tax_rate: Optional[Decimal] = Field(default=None, ge=0)
    discount_amount: Optional[Decimal] = Field(default=None, ge=0)
    status: Optional[str] = None
    notes: Optional[str] = None
    items: Optional[List[PurchaseOrderItemCreate]] = None


class PurchaseOrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    po_number: str
    vendor_id: int
    vendor: Optional[VendorOut] = None
    po_date: str
    currency: str
    tax_rate: Decimal
    discount_amount: Decimal
    expected_subtotal: Decimal
    expected_tax: Decimal
    expected_total: Decimal
    status: str
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime
    items: List[PurchaseOrderItemOut] = Field(default_factory=list)
