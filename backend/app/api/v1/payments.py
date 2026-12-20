from datetime import datetime, timezone
from decimal import Decimal
from math import ceil
from typing import Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.exceptions import ForbiddenException, NotFoundException
from app.models.auth import User
from app.models.commerce import Order, Payment
from app.models.customer import Customer
from app.permissions.rbac import get_scoped_customer_id, require_permission
from app.schemas.commerce import PaymentCreate, PaymentOut, PaymentSimulateRequest
from app.schemas.common import PaginatedResponse
from app.services.audit_service import log_activity
from app.services.payment_service import (
    create_payment_record,
    simulate_payment_failure,
    simulate_payment_success,
)
from app.utils.formatters import format_date_in, format_inr
from app.utils.pdf_generator import build_pdf_document

router = APIRouter(prefix="/payments", tags=["Payments (Simulated)"])


def _serialize_payment(p: Payment, db: Session) -> PaymentOut:
    collector = None
    if p.collected_by_user_id:
        u = db.query(User).filter(User.id == p.collected_by_user_id).first()
        collector = u.full_name if u else None
    return PaymentOut(
        id=p.id,
        payment_code=p.payment_code,
        receipt_number=p.receipt_number,
        idempotency_key=p.idempotency_key,
        customer_id=p.customer_id,
        customer_name=p.customer.full_name if p.customer else None,
        order_id=p.order_id,
        order_code=p.order.order_code if p.order else None,
        gold_account_id=p.gold_account_id,
        scheme_enrolment_id=p.scheme_enrolment_id,
        payment_date=p.payment_date,
        payment_amount=p.payment_amount,
        payment_method=p.payment_method,
        transaction_reference=p.transaction_reference,
        payment_status=p.payment_status,
        collected_by_name=collector,
        is_reconciled=p.is_reconciled,
        reconciled_at=p.reconciled_at,
        notes=p.notes,
        created_at=p.created_at,
    )


@router.get("", response_model=PaginatedResponse[PaymentOut])
def list_payments(
    search: Optional[str] = Query(default=None),
    payment_status: Optional[str] = Query(default=None),
    payment_method: Optional[str] = Query(default=None),
    customer_id: Optional[int] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=200),
    current_user: User = Depends(require_permission("payments:read", "payments:read_own")),
    db: Session = Depends(get_db),
):
    query = db.query(Payment).options(joinedload(Payment.customer), joinedload(Payment.order))
    scoped_cid = get_scoped_customer_id(current_user)
    if scoped_cid is not None:
        query = query.filter(Payment.customer_id == scoped_cid)
    elif customer_id:
        query = query.filter(Payment.customer_id == customer_id)

    if search:
        term = f"%{search.strip()}%"
        query = query.join(Customer).filter(
            or_(
                Payment.payment_code.ilike(term),
                Payment.receipt_number.ilike(term),
                Payment.transaction_reference.ilike(term),
                Customer.full_name.ilike(term),
            )
        )
    if payment_status:
        query = query.filter(Payment.payment_status == payment_status)
    if payment_method:
        query = query.filter(Payment.payment_method == payment_method)

    total = query.count()
    items = query.order_by(Payment.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[_serialize_payment(p, db) for p in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, ceil(total / page_size)),
    )


@router.get("/reconciliation")
def get_reconciliation_summary(
    current_user: User = Depends(require_permission("payments:reconcile", "reports:finance")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(
            Payment.payment_method,
            Payment.payment_status,
            func.count(Payment.id),
            func.coalesce(func.sum(Payment.payment_amount), 0),
        )
        .group_by(Payment.payment_method, Payment.payment_status)
        .all()
    )
    unreconciled = (
        db.query(Payment)
        .options(joinedload(Payment.customer), joinedload(Payment.order))
        .filter(Payment.payment_status == "Successful", Payment.is_reconciled == False)
        .order_by(Payment.id.desc())
        .limit(50)
        .all()
    )
    return {
        "summary": [
            {"payment_method": m, "payment_status": s, "count": cnt, "total_amount": float(amt)}
            for m, s, cnt, amt in rows
        ],
        "unreconciled_items": [_serialize_payment(p, db) for p in unreconciled],
    }


@router.post("/{payment_id}/reconcile", response_model=PaymentOut)
def reconcile_payment(
    payment_id: int,
    current_user: User = Depends(require_permission("payments:reconcile")),
    db: Session = Depends(get_db),
):
    p = db.query(Payment).options(joinedload(Payment.customer), joinedload(Payment.order)).filter(Payment.id == payment_id).first()
    if not p:
        raise NotFoundException("Payment")
    p.is_reconciled = True
    p.reconciled_at = datetime.now(timezone.utc)
    log_activity(
        db,
        user=current_user,
        action="Reconcile Payment",
        module="Payments",
        record_id=p.payment_code,
        description=f"Reconciled payment {p.payment_code}",
    )
    db.commit()
    db.refresh(p)
    return _serialize_payment(p, db)


@router.post("", response_model=PaymentOut, status_code=201)
def create_payment(
    payload: PaymentCreate,
    current_user: User = Depends(require_permission("payments:write", "payments:write_own")),
    db: Session = Depends(get_db),
):
    scoped_cid = get_scoped_customer_id(current_user)
    if scoped_cid is not None and payload.customer_id != scoped_cid:
        raise ForbiddenException("Customers can only submit payments for themselves")

    customer = db.query(Customer).filter(Customer.id == payload.customer_id, Customer.is_deleted == False).first()
    if not customer:
        raise NotFoundException("Customer")

    order_id = payload.order_id
    gold_account_id = payload.gold_account_id
    if order_id:
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            raise NotFoundException("Order")
        if not gold_account_id:
            gold_account_id = order.gold_account_id

    payment, created = create_payment_record(
        db,
        customer_id=customer.id,
        payment_amount=payload.payment_amount,
        payment_method=payload.payment_method,
        order_id=order_id,
        gold_account_id=gold_account_id,
        scheme_enrolment_id=payload.scheme_enrolment_id,
        transaction_reference=payload.transaction_reference,
        idempotency_key=payload.idempotency_key,
        notes=payload.notes,
        user=current_user,
    )
    if created and payload.auto_simulate_success:
        simulate_payment_success(db, payment=payment, user=current_user)

    db.commit()
    db.refresh(payment)
    return _serialize_payment(payment, db)


@router.get("/{payment_id}", response_model=PaymentOut)
def get_payment(
    payment_id: int,
    current_user: User = Depends(require_permission("payments:read", "payments:read_own")),
    db: Session = Depends(get_db),
):
    p = db.query(Payment).options(joinedload(Payment.customer), joinedload(Payment.order)).filter(Payment.id == payment_id).first()
    if not p:
        raise NotFoundException("Payment")
    scoped_cid = get_scoped_customer_id(current_user)
    if scoped_cid is not None and p.customer_id != scoped_cid:
        raise ForbiddenException("Access denied")
    return _serialize_payment(p, db)


@router.post("/{payment_id}/simulate-success", response_model=PaymentOut)
def simulate_success_endpoint(
    payment_id: int,
    payload: Optional[PaymentSimulateRequest] = None,
    current_user: User = Depends(require_permission("payments:write", "payments:write_own")),
    db: Session = Depends(get_db),
):
    p = db.query(Payment).options(joinedload(Payment.customer), joinedload(Payment.order)).filter(Payment.id == payment_id).first()
    if not p:
        raise NotFoundException("Payment")
    scoped_cid = get_scoped_customer_id(current_user)
    if scoped_cid is not None and p.customer_id != scoped_cid:
        raise ForbiddenException("Access denied")

    simulate_payment_success(
        db,
        payment=p,
        user=current_user,
        transaction_reference=payload.transaction_reference if payload else None,
        notes=payload.notes if payload else None,
    )
    db.commit()
    db.refresh(p)
    return _serialize_payment(p, db)


@router.post("/{payment_id}/simulate-failure", response_model=PaymentOut)
def simulate_failure_endpoint(
    payment_id: int,
    payload: Optional[PaymentSimulateRequest] = None,
    current_user: User = Depends(require_permission("payments:write", "payments:write_own")),
    db: Session = Depends(get_db),
):
    p = db.query(Payment).options(joinedload(Payment.customer), joinedload(Payment.order)).filter(Payment.id == payment_id).first()
    if not p:
        raise NotFoundException("Payment")
    scoped_cid = get_scoped_customer_id(current_user)
    if scoped_cid is not None and p.customer_id != scoped_cid:
        raise ForbiddenException("Access denied")

    simulate_payment_failure(
        db,
        payment=p,
        user=current_user,
        notes=payload.notes if payload else None,
    )
    db.commit()
    db.refresh(p)
    return _serialize_payment(p, db)


@router.get("/{payment_id}/receipt/pdf")
def download_payment_receipt_pdf(
    payment_id: int,
    current_user: User = Depends(require_permission("payments:read", "payments:read_own")),
    db: Session = Depends(get_db),
):
    p = db.query(Payment).options(joinedload(Payment.customer), joinedload(Payment.order)).filter(Payment.id == payment_id).first()
    if not p:
        raise NotFoundException("Payment")
    scoped_cid = get_scoped_customer_id(current_user)
    if scoped_cid is not None and p.customer_id != scoped_cid:
        raise ForbiddenException("Access denied")

    pdf_bytes = build_pdf_document(
        title="Simulated Payment Receipt",
        subtitle=f"Receipt {p.receipt_number} ({p.payment_code})",
        meta_rows=[
            ("Customer", f"{p.customer.full_name} ({p.customer.customer_code})"),
            ("Payment Date", format_date_in(p.payment_date)),
            ("Payment Method", p.payment_method),
            ("Reference", p.transaction_reference or "-"),
            ("Status", p.payment_status),
            ("Amount", format_inr(p.payment_amount)),
        ],
        table_headers=["Receipt No.", "Order Code", "Method", "Status", "Amount"],
        table_rows=[
            [
                p.receipt_number,
                p.order.order_code if p.order else "-",
                p.payment_method,
                p.payment_status,
                format_inr(p.payment_amount),
            ]
        ],
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=receipt_{p.receipt_number}.pdf"},
    )
