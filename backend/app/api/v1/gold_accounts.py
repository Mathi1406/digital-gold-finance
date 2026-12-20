import csv
from datetime import date
from decimal import Decimal
from io import StringIO
from math import ceil
from typing import Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.exceptions import ForbiddenException, NotFoundException
from app.models.auth import User
from app.models.customer import Customer
from app.models.gold import GoldAccount, GoldTransaction
from app.permissions.rbac import get_scoped_customer_id, require_permission
from app.schemas.common import PaginatedResponse
from app.schemas.gold import (
    GoldAccountCreate,
    GoldAccountOut,
    GoldTransactionCreate,
    GoldTransactionOut,
    GoldTransferCreate,
)
from app.services.audit_service import create_notification, log_activity
from app.services.gold_service import get_active_rate, record_gold_transaction, transfer_gold
from app.utils.formatters import format_date_in, format_grams, format_inr, next_code
from app.utils.pdf_generator import build_pdf_document

router = APIRouter(prefix="/gold-accounts", tags=["Digital Gold Accounts"])


def _serialize_account(acc: GoldAccount, db: Session) -> GoldAccountOut:
    rate = get_active_rate(db, acc.gold_purity)
    rate_val = rate.rate_per_gram if rate else Decimal("0.00")
    est_val = (Decimal(str(acc.current_balance)) * rate_val).quantize(Decimal("0.01"))
    txn_count = db.query(func.count(GoldTransaction.id)).filter(GoldTransaction.gold_account_id == acc.id).scalar() or 0
    return GoldAccountOut(
        id=acc.id,
        account_code=acc.account_code,
        account_number=acc.account_number,
        customer_id=acc.customer_id,
        customer_name=acc.customer.full_name if acc.customer else None,
        customer_code=acc.customer.customer_code if acc.customer else None,
        account_type=acc.account_type,
        gold_purity=acc.gold_purity,
        opening_date=acc.opening_date,
        opening_balance=acc.opening_balance,
        current_balance=acc.current_balance,
        total_purchased_gold=acc.total_purchased_gold,
        total_redeemed_gold=acc.total_redeemed_gold,
        account_status=acc.account_status,
        current_rate=rate_val,
        estimated_value=est_val,
        total_transactions=txn_count,
        created_at=acc.created_at,
    )


def _serialize_txn(t: GoldTransaction) -> GoldTransactionOut:
    return GoldTransactionOut(
        id=t.id,
        transaction_code=t.transaction_code,
        gold_account_id=t.gold_account_id,
        account_number=t.gold_account.account_number if t.gold_account else None,
        customer_name=t.gold_account.customer.full_name if (t.gold_account and t.gold_account.customer) else None,
        transaction_type=t.transaction_type,
        grams=t.grams,
        rate_per_gram=t.rate_per_gram,
        amount=t.amount,
        balance_before=t.balance_before,
        balance_after=t.balance_after,
        reference_transaction_id=t.reference_transaction_id,
        order_id=t.order_id,
        description=t.description,
        transaction_date=t.transaction_date,
        created_at=t.created_at,
    )


@router.get("", response_model=PaginatedResponse[GoldAccountOut])
def list_gold_accounts(
    search: Optional[str] = Query(default=None),
    customer_id: Optional[int] = Query(default=None),
    gold_purity: Optional[str] = Query(default=None),
    account_status: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=200),
    current_user: User = Depends(require_permission("gold_accounts:read", "gold_accounts:read_own")),
    db: Session = Depends(get_db),
):
    query = db.query(GoldAccount).options(joinedload(GoldAccount.customer))
    scoped_cid = get_scoped_customer_id(current_user)
    if scoped_cid is not None:
        query = query.filter(GoldAccount.customer_id == scoped_cid)
    elif customer_id:
        query = query.filter(GoldAccount.customer_id == customer_id)

    if search:
        term = f"%{search.strip()}%"
        query = query.join(Customer).filter(
            or_(
                GoldAccount.account_number.ilike(term),
                GoldAccount.account_code.ilike(term),
                Customer.full_name.ilike(term),
                Customer.customer_code.ilike(term),
            )
        )
    if gold_purity:
        query = query.filter(GoldAccount.gold_purity == gold_purity)
    if account_status:
        query = query.filter(GoldAccount.account_status == account_status)

    total = query.count()
    items = query.order_by(GoldAccount.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[_serialize_account(a, db) for a in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, ceil(total / page_size)),
    )


@router.get("/transactions/all", response_model=PaginatedResponse[GoldTransactionOut])
def list_all_gold_transactions(
    search: Optional[str] = Query(default=None),
    transaction_type: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    current_user: User = Depends(require_permission("gold_accounts:read", "gold_accounts:read_own")),
    db: Session = Depends(get_db),
):
    query = db.query(GoldTransaction).options(
        joinedload(GoldTransaction.gold_account).joinedload(GoldAccount.customer)
    )
    scoped_cid = get_scoped_customer_id(current_user)
    if scoped_cid is not None:
        query = query.join(GoldAccount).filter(GoldAccount.customer_id == scoped_cid)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(GoldTransaction.transaction_code.ilike(term), GoldTransaction.description.ilike(term))
        )
    if transaction_type:
        query = query.filter(GoldTransaction.transaction_type == transaction_type)

    total = query.count()
    items = query.order_by(GoldTransaction.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[_serialize_txn(t) for t in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, ceil(total / page_size)),
    )


@router.post("", response_model=GoldAccountOut, status_code=201)
def create_gold_account(
    payload: GoldAccountCreate,
    current_user: User = Depends(require_permission("gold_accounts:write")),
    db: Session = Depends(get_db),
):
    customer = db.query(Customer).filter(Customer.id == payload.customer_id, Customer.is_deleted == False).first()
    if not customer:
        raise NotFoundException("Customer")

    max_id = db.query(func.max(GoldAccount.id)).scalar()
    seq = (max_id or 0) + 1
    acc = GoldAccount(
        account_code=next_code("GA", max_id, 5),
        account_number=f"AUG-{payload.gold_purity}-{seq:06d}",
        customer_id=customer.id,
        account_type=f"{payload.gold_purity} Gold",
        gold_purity=payload.gold_purity,
        opening_date=payload.opening_date or date.today(),
        opening_balance=payload.opening_balance,
        current_balance=Decimal("0.0000"),
        account_status="Active",
    )
    db.add(acc)
    db.flush()

    if payload.opening_balance > Decimal("0"):
        rate = get_active_rate(db, payload.gold_purity)
        record_gold_transaction(
            db,
            account=acc,
            transaction_type="Credit",
            grams=payload.opening_balance,
            rate_per_gram=rate.rate_per_gram if rate else Decimal("0.00"),
            description="Opening balance credit",
            user=current_user,
        )

    create_notification(
        db,
        title="Gold Account Created",
        message=f"Created {acc.account_type} account {acc.account_number} for {customer.full_name}.",
        category="Gold Account",
        severity="info",
        link=f"/gold-accounts/{acc.id}",
    )
    log_activity(
        db,
        user=current_user,
        action="Create Gold Account",
        module="Gold Accounts",
        record_id=acc.account_number,
        description=f"Opened {acc.account_type} account {acc.account_number} for {customer.customer_code}",
    )
    db.commit()
    db.refresh(acc)
    return _serialize_account(acc, db)


@router.get("/{account_id}", response_model=GoldAccountOut)
def get_gold_account(
    account_id: int,
    current_user: User = Depends(require_permission("gold_accounts:read", "gold_accounts:read_own")),
    db: Session = Depends(get_db),
):
    acc = db.query(GoldAccount).options(joinedload(GoldAccount.customer)).filter(GoldAccount.id == account_id).first()
    if not acc:
        raise NotFoundException("Gold Account")
    scoped_cid = get_scoped_customer_id(current_user)
    if scoped_cid is not None and acc.customer_id != scoped_cid:
        raise ForbiddenException("You can only access your own gold accounts")
    return _serialize_account(acc, db)


@router.get("/{account_id}/transactions", response_model=PaginatedResponse[GoldTransactionOut])
def get_account_transactions(
    account_id: int,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    current_user: User = Depends(require_permission("gold_accounts:read", "gold_accounts:read_own")),
    db: Session = Depends(get_db),
):
    acc = db.query(GoldAccount).filter(GoldAccount.id == account_id).first()
    if not acc:
        raise NotFoundException("Gold Account")
    scoped_cid = get_scoped_customer_id(current_user)
    if scoped_cid is not None and acc.customer_id != scoped_cid:
        raise ForbiddenException("You can only access your own gold account transactions")

    query = (
        db.query(GoldTransaction)
        .options(joinedload(GoldTransaction.gold_account).joinedload(GoldAccount.customer))
        .filter(GoldTransaction.gold_account_id == account_id)
    )
    total = query.count()
    items = query.order_by(GoldTransaction.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[_serialize_txn(t) for t in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, ceil(total / page_size)),
    )


@router.post("/{account_id}/transactions", response_model=GoldTransactionOut, status_code=201)
def create_account_transaction(
    account_id: int,
    payload: GoldTransactionCreate,
    current_user: User = Depends(require_permission("gold_accounts:write")),
    db: Session = Depends(get_db),
):
    acc = db.query(GoldAccount).options(joinedload(GoldAccount.customer)).filter(GoldAccount.id == account_id).first()
    if not acc:
        raise NotFoundException("Gold Account")

    rate_val = payload.rate_per_gram
    if rate_val is None:
        rate = get_active_rate(db, acc.gold_purity)
        rate_val = rate.rate_per_gram if rate else Decimal("0.00")

    txn = record_gold_transaction(
        db,
        account=acc,
        transaction_type=payload.transaction_type,
        grams=payload.grams,
        rate_per_gram=rate_val,
        description=payload.description,
        reference_transaction_id=payload.reference_transaction_id,
        user=current_user,
    )
    db.commit()
    db.refresh(txn)
    return _serialize_txn(txn)


@router.post("/transfer")
def transfer_between_accounts(
    payload: GoldTransferCreate,
    current_user: User = Depends(require_permission("gold_accounts:write")),
    db: Session = Depends(get_db),
):
    from_acc = db.query(GoldAccount).filter(GoldAccount.id == payload.from_account_id).first()
    to_acc = db.query(GoldAccount).filter(GoldAccount.id == payload.to_account_id).first()
    if not from_acc or not to_acc:
        raise NotFoundException("Gold Account")

    out_txn, in_txn = transfer_gold(
        db,
        from_account=from_acc,
        to_account=to_acc,
        grams=payload.grams,
        user=current_user,
        description=payload.description,
    )
    db.commit()
    return {
        "message": "Transfer completed",
        "debit_transaction": out_txn.transaction_code,
        "credit_transaction": in_txn.transaction_code,
    }


@router.post("/{account_id}/freeze", response_model=GoldAccountOut)
def freeze_account(
    account_id: int,
    current_user: User = Depends(require_permission("gold_accounts:write")),
    db: Session = Depends(get_db),
):
    acc = db.query(GoldAccount).options(joinedload(GoldAccount.customer)).filter(GoldAccount.id == account_id).first()
    if not acc:
        raise NotFoundException("Gold Account")
    acc.account_status = "Frozen"
    log_activity(
        db,
        user=current_user,
        action="Freeze Account",
        module="Gold Accounts",
        record_id=acc.account_number,
        description=f"Froze gold account {acc.account_number}",
    )
    db.commit()
    return _serialize_account(acc, db)


@router.post("/{account_id}/activate", response_model=GoldAccountOut)
def activate_account(
    account_id: int,
    current_user: User = Depends(require_permission("gold_accounts:write")),
    db: Session = Depends(get_db),
):
    acc = db.query(GoldAccount).options(joinedload(GoldAccount.customer)).filter(GoldAccount.id == account_id).first()
    if not acc:
        raise NotFoundException("Gold Account")
    acc.account_status = "Active"
    log_activity(
        db,
        user=current_user,
        action="Activate Account",
        module="Gold Accounts",
        record_id=acc.account_number,
        description=f"Activated gold account {acc.account_number}",
    )
    db.commit()
    return _serialize_account(acc, db)


@router.get("/{account_id}/statement/pdf")
def download_account_statement_pdf(
    account_id: int,
    current_user: User = Depends(require_permission("gold_accounts:read", "gold_accounts:read_own")),
    db: Session = Depends(get_db),
):
    acc = db.query(GoldAccount).options(joinedload(GoldAccount.customer)).filter(GoldAccount.id == account_id).first()
    if not acc:
        raise NotFoundException("Gold Account")
    scoped_cid = get_scoped_customer_id(current_user)
    if scoped_cid is not None and acc.customer_id != scoped_cid:
        raise ForbiddenException("Access denied")

    txns = (
        db.query(GoldTransaction)
        .filter(GoldTransaction.gold_account_id == acc.id)
        .order_by(GoldTransaction.id.desc())
        .all()
    )
    pdf_bytes = build_pdf_document(
        title="Digital Gold Account Statement",
        subtitle=f"Account: {acc.account_number} ({acc.account_type}) — DEMO STATEMENT",
        meta_rows=[
            ("Customer", f"{acc.customer.full_name} ({acc.customer.customer_code})"),
            ("Account Status", acc.account_status),
            ("Opening Date", format_date_in(acc.opening_date)),
            ("Current Balance", format_grams(acc.current_balance)),
        ],
        table_headers=["Txn ID", "Date", "Type", "Grams", "Rate", "Amount", "Balance After"],
        table_rows=[
            [
                t.transaction_code,
                format_date_in(t.transaction_date),
                t.transaction_type,
                format_grams(t.grams),
                format_inr(t.rate_per_gram),
                format_inr(t.amount),
                format_grams(t.balance_after),
            ]
            for t in txns
        ],
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=statement_{acc.account_number}.pdf"},
    )
