import csv
from datetime import datetime, timezone
from decimal import Decimal
from io import StringIO
from math import ceil
from typing import Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import NotFoundException
from app.models.auth import User
from app.models.commerce import Product
from app.permissions.rbac import require_permission
from app.schemas.commerce import ProductCreate, ProductOut, ProductUpdate
from app.schemas.common import MessageResponse, PaginatedResponse
from app.services.audit_service import log_activity
from app.services.gold_service import get_active_rate
from app.utils.formatters import next_code

router = APIRouter(prefix="/products", tags=["Products"])


def _serialize_product(p: Product, db: Session) -> ProductOut:
    rate = get_active_rate(db, p.purity)
    rate_val = rate.rate_per_gram if rate else Decimal("0.00")
    metal_val = Decimal(str(p.net_weight)) * rate_val
    wastage_val = metal_val * (Decimal(str(p.wastage_percentage)) / Decimal("100"))
    est_price = (metal_val + wastage_val + Decimal(str(p.making_charges))).quantize(Decimal("0.01"))
    return ProductOut(
        id=p.id,
        product_code=p.product_code,
        name=p.name,
        category=p.category,
        metal_type=p.metal_type,
        purity=p.purity,
        gross_weight=p.gross_weight,
        net_weight=p.net_weight,
        stone_weight=p.stone_weight,
        making_charges=p.making_charges,
        wastage_percentage=p.wastage_percentage,
        image_url=p.image_url,
        description=p.description,
        availability_status=p.availability_status,
        estimated_price=est_price,
        created_at=p.created_at,
    )


@router.get("", response_model=PaginatedResponse[ProductOut])
def list_products(
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    purity: Optional[str] = Query(default=None),
    availability_status: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=16, ge=1, le=200),
    current_user: User = Depends(require_permission("products:read")),
    db: Session = Depends(get_db),
):
    query = db.query(Product).filter(Product.is_deleted == False)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(or_(Product.name.ilike(term), Product.product_code.ilike(term), Product.category.ilike(term)))
    if category:
        query = query.filter(Product.category == category)
    if purity:
        query = query.filter(Product.purity == purity)
    if availability_status:
        query = query.filter(Product.availability_status == availability_status)

    total = query.count()
    items = query.order_by(Product.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[_serialize_product(p, db) for p in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, ceil(total / page_size)),
    )


@router.get("/export/csv")
def export_products_csv(
    current_user: User = Depends(require_permission("products:read")),
    db: Session = Depends(get_db),
):
    products = db.query(Product).filter(Product.is_deleted == False).order_by(Product.id.asc()).all()
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Code", "Name", "Category", "Metal", "Purity", "Gross (g)", "Net (g)", "Making (INR)", "Wastage %", "Status"])
    for p in products:
        writer.writerow([
            p.product_code, p.name, p.category, p.metal_type, p.purity,
            f"{p.gross_weight:.4f}", f"{p.net_weight:.4f}", f"{p.making_charges:.2f}",
            f"{p.wastage_percentage:.2f}", p.availability_status,
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=products_export.csv"},
    )


@router.post("", response_model=ProductOut, status_code=201)
def create_product(
    payload: ProductCreate,
    current_user: User = Depends(require_permission("products:write")),
    db: Session = Depends(get_db),
):
    max_id = db.query(func.max(Product.id)).scalar()
    code = payload.product_code or next_code("PRD", max_id, 5)
    prod = Product(
        product_code=code,
        name=payload.name.strip(),
        category=payload.category,
        metal_type=payload.metal_type,
        purity=payload.purity,
        gross_weight=payload.gross_weight,
        net_weight=payload.net_weight,
        stone_weight=payload.stone_weight,
        making_charges=payload.making_charges,
        wastage_percentage=payload.wastage_percentage,
        image_url=payload.image_url,
        description=payload.description,
        availability_status=payload.availability_status,
    )
    db.add(prod)
    db.flush()
    log_activity(
        db,
        user=current_user,
        action="Create Product",
        module="Products",
        record_id=prod.product_code,
        description=f"Added product {prod.name} ({prod.product_code})",
    )
    db.commit()
    db.refresh(prod)
    return _serialize_product(prod, db)


@router.get("/{product_id}", response_model=ProductOut)
def get_product(
    product_id: int,
    current_user: User = Depends(require_permission("products:read")),
    db: Session = Depends(get_db),
):
    prod = db.query(Product).filter(Product.id == product_id, Product.is_deleted == False).first()
    if not prod:
        raise NotFoundException("Product")
    return _serialize_product(prod, db)


@router.put("/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int,
    payload: ProductUpdate,
    current_user: User = Depends(require_permission("products:write")),
    db: Session = Depends(get_db),
):
    prod = db.query(Product).filter(Product.id == product_id, Product.is_deleted == False).first()
    if not prod:
        raise NotFoundException("Product")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(prod, k, v)
    log_activity(
        db,
        user=current_user,
        action="Update Product",
        module="Products",
        record_id=prod.product_code,
        description=f"Updated product {prod.name} ({prod.product_code})",
    )
    db.commit()
    db.refresh(prod)
    return _serialize_product(prod, db)


@router.delete("/{product_id}", response_model=MessageResponse)
def delete_product(
    product_id: int,
    current_user: User = Depends(require_permission("products:delete")),
    db: Session = Depends(get_db),
):
    prod = db.query(Product).filter(Product.id == product_id, Product.is_deleted == False).first()
    if not prod:
        raise NotFoundException("Product")
    prod.is_deleted = True
    prod.deleted_at = datetime.now(timezone.utc)
    db.commit()
    return MessageResponse(message=f"Product {prod.product_code} deleted")
