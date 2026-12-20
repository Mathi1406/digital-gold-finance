import csv
from datetime import date, datetime, timezone
from decimal import Decimal
from io import StringIO
from math import ceil
from typing import Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.exceptions import ConflictException, ForbiddenException, NotFoundException
from app.models.auth import User
from app.models.customer import Customer
from app.models.gold import GoldAccount
from app.permissions.rbac import get_scoped_customer_id, require_permission
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.customer import CustomerCreate, CustomerOut, CustomerUpdate
from app.services.audit_service import create_notification, log_activity, log_audit
from app.utils.formatters import next_code

router = APIRouter(prefix="/customers", tags=["Customers"])


def _serialize_customer(c: Customer) -> CustomerOut:
    active_accounts = [a for a in (c.gold_accounts or []) if a.account_status == "Active"]
    total_balance = sum((Decimal(str(a.current_balance)) for a in (c.gold_accounts or [])), Decimal("0.0000"))
    return CustomerOut(
        id=c.id,
        customer_code=c.customer_code,
        full_name=c.full_name,
        mobile_number=c.mobile_number,
        email=c.email,
        date_of_birth=c.date_of_birth,
        gender=c.gender,
        address=c.address,
        city=c.city,
        state=c.state,
        pincode=c.pincode,
        registration_date=c.registration_date,
        customer_type=c.customer_type,
        customer_status=c.customer_status,
        assigned_staff_id=c.assigned_staff_id,
        branch_id=c.branch_id,
        kyc_status=c.kyc_status,
        verification_status=c.verification_status,
        verification_date=c.verification_date,
        document_type=c.document_type,
        document_reference=c.document_reference,
        total_gold_balance=total_balance.quantize(Decimal("0.0001")),
        active_accounts_count=len(active_accounts),
        assigned_staff_name=c.assigned_staff.full_name if c.assigned_staff else None,
        created_at=c.created_at,
        updated_at=c.updated_at,
    )


@router.get("", response_model=PaginatedResponse[CustomerOut])
def list_customers(
    search: Optional[str] = Query(default=None),
    customer_status: Optional[str] = Query(default=None),
    kyc_status: Optional[str] = Query(default=None),
    customer_type: Optional[str] = Query(default=None),
    sort_by: str = Query(default="id"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=200),
    current_user: User = Depends(require_permission("customers:read", "customers:read_own")),
    db: Session = Depends(get_db),
):
    query = (
        db.query(Customer)
        .options(joinedload(Customer.gold_accounts), joinedload(Customer.assigned_staff))
        .filter(Customer.is_deleted == False)
    )
    scoped_cid = get_scoped_customer_id(current_user)
    if scoped_cid is not None:
        query = query.filter(Customer.id == scoped_cid)

    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Customer.full_name.ilike(term),
                Customer.customer_code.ilike(term),
                Customer.mobile_number.ilike(term),
                Customer.email.ilike(term),
                Customer.city.ilike(term),
            )
        )
    if customer_status:
        query = query.filter(Customer.customer_status == customer_status)
    if kyc_status:
        query = query.filter(Customer.kyc_status == kyc_status)
    if customer_type:
        query = query.filter(Customer.customer_type == customer_type)

    sort_col = getattr(Customer, sort_by, Customer.id)
    query = query.order_by(sort_col.asc() if sort_dir == "asc" else sort_col.desc())

    total = query.count()
    items = query.offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[_serialize_customer(c) for c in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, ceil(total / page_size)),
    )


@router.get("/export/csv")
def export_customers_csv(
    search: Optional[str] = Query(default=None),
    customer_status: Optional[str] = Query(default=None),
    kyc_status: Optional[str] = Query(default=None),
    current_user: User = Depends(require_permission("customers:read")),
    db: Session = Depends(get_db),
):
    query = db.query(Customer).options(joinedload(Customer.gold_accounts)).filter(Customer.is_deleted == False)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(Customer.full_name.ilike(term), Customer.customer_code.ilike(term), Customer.email.ilike(term))
        )
    if customer_status:
        query = query.filter(Customer.customer_status == customer_status)
    if kyc_status:
        query = query.filter(Customer.kyc_status == kyc_status)

    customers = query.order_by(Customer.id.asc()).all()
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Customer ID", "Full Name", "Mobile", "Email", "City", "State",
        "Registration Date", "Type", "KYC Status", "Status", "Total Gold (g)"
    ])
    for c in customers:
        total_bal = sum((Decimal(str(a.current_balance)) for a in c.gold_accounts), Decimal("0.0000"))
        writer.writerow([
            c.customer_code, c.full_name, c.mobile_number, c.email,
            c.city or "", c.state or "", c.registration_date.strftime("%d-%m-%Y"),
            c.customer_type, c.kyc_status, c.customer_status, f"{total_bal:.4f}",
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=customers_export.csv"},
    )


@router.post("", response_model=CustomerOut, status_code=201)
def create_customer(
    payload: CustomerCreate,
    current_user: User = Depends(require_permission("customers:write")),
    db: Session = Depends(get_db),
):
    existing = db.query(Customer).filter(Customer.email == payload.email.lower().strip(), Customer.is_deleted == False).first()
    if existing:
        raise ConflictException("A customer with this email already exists")

    max_id = db.query(func.max(Customer.id)).scalar()
    customer = Customer(
        customer_code=next_code("CUST", max_id, 5),
        full_name=payload.full_name.strip(),
        mobile_number=payload.mobile_number.strip(),
        email=payload.email.lower().strip(),
        date_of_birth=payload.date_of_birth,
        gender=payload.gender,
        address=payload.address,
        city=payload.city,
        state=payload.state,
        pincode=payload.pincode,
        registration_date=payload.registration_date or date.today(),
        customer_type=payload.customer_type,
        customer_status=payload.customer_status,
        assigned_staff_id=payload.assigned_staff_id,
        branch_id=payload.branch_id,
        kyc_status=payload.kyc_status,
        verification_status=payload.verification_status,
        verification_date=payload.verification_date,
        document_type=payload.document_type,
        document_reference=payload.document_reference,
    )
    db.add(customer)
    db.flush()

    create_notification(
        db,
        title="New Customer Registered",
        message=f"Customer {customer.full_name} ({customer.customer_code}) has been registered.",
        category="Customer",
        severity="info",
        link=f"/customers/{customer.id}",
    )
    log_activity(
        db,
        user=current_user,
        action="Create Customer",
        module="Customers",
        record_id=customer.customer_code,
        description=f"Registered customer {customer.full_name} ({customer.customer_code})",
    )
    db.commit()
    db.refresh(customer)
    return _serialize_customer(customer)


@router.get("/{customer_id}", response_model=CustomerOut)
def get_customer(
    customer_id: int,
    current_user: User = Depends(require_permission("customers:read", "customers:read_own")),
    db: Session = Depends(get_db),
):
    scoped_cid = get_scoped_customer_id(current_user)
    if scoped_cid is not None and scoped_cid != customer_id:
        raise ForbiddenException("You can only view your own customer profile")

    customer = (
        db.query(Customer)
        .options(joinedload(Customer.gold_accounts), joinedload(Customer.assigned_staff))
        .filter(Customer.id == customer_id, Customer.is_deleted == False)
        .first()
    )
    if not customer:
        raise NotFoundException("Customer")
    return _serialize_customer(customer)


@router.put("/{customer_id}", response_model=CustomerOut)
def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    current_user: User = Depends(require_permission("customers:write")),
    db: Session = Depends(get_db),
):
    customer = db.query(Customer).filter(Customer.id == customer_id, Customer.is_deleted == False).first()
    if not customer:
        raise NotFoundException("Customer")

    before = {"status": customer.customer_status, "kyc_status": customer.kyc_status}
    update_data = payload.model_dump(exclude_unset=True)
    for k, v in update_data.items():
        setattr(customer, k, v)

    log_activity(
        db,
        user=current_user,
        action="Update Customer",
        module="Customers",
        record_id=customer.customer_code,
        description=f"Updated customer {customer.full_name} ({customer.customer_code})",
    )
    log_audit(
        db,
        user=current_user,
        action="UPDATE_CUSTOMER",
        entity_type="customer",
        entity_id=customer.id,
        before_state=before,
        after_state={"status": customer.customer_status, "kyc_status": customer.kyc_status},
    )
    db.commit()
    db.refresh(customer)
    return _serialize_customer(customer)


@router.delete("/{customer_id}", response_model=MessageResponse)
def soft_delete_customer(
    customer_id: int,
    current_user: User = Depends(require_permission("customers:delete")),
    db: Session = Depends(get_db),
):
    customer = db.query(Customer).filter(Customer.id == customer_id, Customer.is_deleted == False).first()
    if not customer:
        raise NotFoundException("Customer")
    customer.is_deleted = True
    customer.deleted_at = datetime.now(timezone.utc)
    customer.customer_status = "Inactive"

    log_activity(
        db,
        user=current_user,
        action="Soft Delete Customer",
        module="Customers",
        record_id=customer.customer_code,
        description=f"Soft-deleted customer {customer.full_name} ({customer.customer_code})",
    )
    db.commit()
    return MessageResponse(message=f"Customer {customer.customer_code} deactivated")
