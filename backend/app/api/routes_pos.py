from decimal import Decimal
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.database.session import get_db
from app.models.models import PurchaseOrder, PurchaseOrderItem, Vendor
from app.schemas.po import (
    PurchaseOrderCreate,
    PurchaseOrderOut,
    PurchaseOrderUpdate,
    VendorCreate,
    VendorOut,
)
from app.verification.arithmetic import round_currency

router = APIRouter(prefix="/api", tags=["Purchase Orders & Vendors"])


@router.get("/vendors", response_model=List[VendorOut])
def list_vendors(db: Session = Depends(get_db)):
    return db.query(Vendor).order_by(Vendor.name.asc()).all()


@router.post("/vendors", response_model=VendorOut, status_code=201)
def create_vendor(payload: VendorCreate, db: Session = Depends(get_db)):
    if db.query(Vendor).filter(Vendor.code == payload.code).first():
        raise HTTPException(status_code=400, detail=f"Vendor code '{payload.code}' already exists.")
    v = Vendor(**payload.model_dump())
    db.add(v)
    db.commit()
    db.refresh(v)
    return v


def _compute_po_totals(items, tax_rate: Decimal, discount_amount: Decimal, currency: str):
    subtotal = Decimal("0.00")
    computed_items = []
    for item in items:
        lt = round_currency(
            item.ordered_quantity * item.unit_price - item.discount_amount, currency
        )
        subtotal += lt
        computed_items.append((item, lt))
    subtotal = round_currency(subtotal, currency)
    taxable = max(Decimal("0.00"), subtotal - discount_amount)
    expected_tax = round_currency(taxable * tax_rate, currency)
    expected_total = round_currency(taxable + expected_tax, currency)
    return subtotal, expected_tax, expected_total, computed_items


@router.get("/purchase-orders", response_model=List[PurchaseOrderOut])
def list_purchase_orders(
    search: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
):
    q = db.query(PurchaseOrder).options(
        joinedload(PurchaseOrder.vendor), joinedload(PurchaseOrder.items)
    )
    if status and status != "ALL":
        q = q.filter(PurchaseOrder.status == status)
    if search:
        like = f"%{search}%"
        q = q.join(Vendor).filter(
            (PurchaseOrder.po_number.ilike(like))
            | (Vendor.name.ilike(like))
            | (PurchaseOrder.notes.ilike(like))
        )
    return q.order_by(PurchaseOrder.created_at.desc()).all()


@router.get("/purchase-orders/{po_id}", response_model=PurchaseOrderOut)
def get_purchase_order(po_id: int, db: Session = Depends(get_db)):
    po = (
        db.query(PurchaseOrder)
        .options(joinedload(PurchaseOrder.vendor), joinedload(PurchaseOrder.items))
        .filter(PurchaseOrder.id == po_id)
        .first()
    )
    if not po:
        raise HTTPException(status_code=404, detail="Purchase Order not found.")
    return po


@router.post("/purchase-orders", response_model=PurchaseOrderOut, status_code=201)
def create_purchase_order(payload: PurchaseOrderCreate, db: Session = Depends(get_db)):
    if db.query(PurchaseOrder).filter(PurchaseOrder.po_number == payload.po_number).first():
        raise HTTPException(status_code=400, detail=f"PO '{payload.po_number}' already exists.")

    vendor = None
    if payload.vendor_id:
        vendor = db.query(Vendor).filter(Vendor.id == payload.vendor_id).first()
    elif payload.vendor_name:
        vendor = db.query(Vendor).filter(Vendor.name.ilike(payload.vendor_name)).first()
        if not vendor:
            code = payload.vendor_code or f"VEND-{payload.vendor_name[:6].upper().replace(' ', '')}"
            vendor = Vendor(
                name=payload.vendor_name,
                code=code,
                default_currency=payload.currency,
            )
            db.add(vendor)
            db.flush()

    if not vendor:
        raise HTTPException(status_code=400, detail="Valid vendor_id or vendor_name is required.")

    subtotal, expected_tax, expected_total, computed_items = _compute_po_totals(
        payload.items, payload.tax_rate, payload.discount_amount, payload.currency
    )

    po = PurchaseOrder(
        po_number=payload.po_number,
        vendor_id=vendor.id,
        po_date=payload.po_date,
        currency=payload.currency,
        tax_rate=payload.tax_rate,
        discount_amount=payload.discount_amount,
        expected_subtotal=subtotal,
        expected_tax=expected_tax,
        expected_total=expected_total,
        status=payload.status,
        notes=payload.notes,
    )
    db.add(po)
    db.flush()

    for item, lt in computed_items:
        db.add(
            PurchaseOrderItem(
                purchase_order_id=po.id,
                sku=item.sku,
                description=item.description,
                ordered_quantity=item.ordered_quantity,
                unit_price=item.unit_price,
                tax_rate=item.tax_rate,
                discount_amount=item.discount_amount,
                line_total=lt,
            )
        )
    db.commit()
    return get_purchase_order(po.id, db)


@router.put("/purchase-orders/{po_id}", response_model=PurchaseOrderOut)
def update_purchase_order(
    po_id: int, payload: PurchaseOrderUpdate, db: Session = Depends(get_db)
):
    po = db.query(PurchaseOrder).filter(PurchaseOrder.id == po_id).first()
    if not po:
        raise HTTPException(status_code=404, detail="Purchase Order not found.")

    if payload.po_number is not None:
        po.po_number = payload.po_number
    if payload.vendor_id is not None:
        po.vendor_id = payload.vendor_id
    if payload.po_date is not None:
        po.po_date = payload.po_date
    if payload.currency is not None:
        po.currency = payload.currency
    if payload.tax_rate is not None:
        po.tax_rate = payload.tax_rate
    if payload.discount_amount is not None:
        po.discount_amount = payload.discount_amount
    if payload.status is not None:
        po.status = payload.status
    if payload.notes is not None:
        po.notes = payload.notes

    if payload.items is not None:
        db.query(PurchaseOrderItem).filter(
            PurchaseOrderItem.purchase_order_id == po.id
        ).delete()
        subtotal, expected_tax, expected_total, computed_items = _compute_po_totals(
            payload.items, po.tax_rate, po.discount_amount, po.currency
        )
        po.expected_subtotal = subtotal
        po.expected_tax = expected_tax
        po.expected_total = expected_total
        for item, lt in computed_items:
            db.add(
                PurchaseOrderItem(
                    purchase_order_id=po.id,
                    sku=item.sku,
                    description=item.description,
                    ordered_quantity=item.ordered_quantity,
                    unit_price=item.unit_price,
                    tax_rate=item.tax_rate,
                    discount_amount=item.discount_amount,
                    line_total=lt,
                )
            )
    else:
        # Recompute header tax/total if rate or discount changed
        existing_items = db.query(PurchaseOrderItem).filter(
            PurchaseOrderItem.purchase_order_id == po.id
        ).all()
        subtotal = round_currency(
            sum((Decimal(str(i.line_total)) for i in existing_items), Decimal("0.00")),
            po.currency,
        )
        taxable = max(Decimal("0.00"), subtotal - Decimal(str(po.discount_amount)))
        po.expected_subtotal = subtotal
        po.expected_tax = round_currency(taxable * Decimal(str(po.tax_rate)), po.currency)
        po.expected_total = round_currency(taxable + po.expected_tax, po.currency)

    db.commit()
    return get_purchase_order(po.id, db)


@router.delete("/purchase-orders/{po_id}")
def delete_purchase_order(po_id: int, db: Session = Depends(get_db)):
    po = db.query(PurchaseOrder).filter(PurchaseOrder.id == po_id).first()
    if not po:
        raise HTTPException(status_code=404, detail="Purchase Order not found.")
    db.delete(po)
    db.commit()
    return {"deleted": True, "po_id": po_id}
