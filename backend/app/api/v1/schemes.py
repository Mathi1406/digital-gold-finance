from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from math import ceil
from typing import Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.exceptions import BadRequestException, ForbiddenException, NotFoundException
from app.models.auth import User
from app.models.customer import Customer
from app.models.scheme import Scheme, SchemeEnrolment, SchemeInstalment
from app.permissions.rbac import get_scoped_customer_id, require_permission
from app.schemas.common import PaginatedResponse
from app.schemas.scheme import (
    SchemeCreate,
    SchemeEnrolmentCreate,
    SchemeEnrolmentOut,
    SchemeInstalmentCreate,
    SchemeInstalmentOut,
    SchemeOut,
    SchemeUpdate,
)
from app.services.audit_service import create_notification, log_activity
from app.services.gold_service import get_active_rate
from app.services.payment_service import create_payment_record, simulate_payment_success
from app.utils.formatters import format_date_in, format_grams, format_inr, next_code
from app.utils.pdf_generator import build_pdf_document

router = APIRouter(prefix="/schemes", tags=["Schemes"])


def _serialize_scheme(s: Scheme, db: Session) -> SchemeOut:
    cnt = db.query(func.count(SchemeEnrolment.id)).filter(SchemeEnrolment.scheme_id == s.id).scalar() or 0
    return SchemeOut(
        id=s.id,
        scheme_code=s.scheme_code,
        scheme_name=s.scheme_name,
        scheme_type=s.scheme_type,
        minimum_amount=s.minimum_amount,
        maximum_amount=s.maximum_amount,
        duration_months=s.duration_months,
        instalment_frequency=s.instalment_frequency,
        number_of_instalments=s.number_of_instalments,
        eligibility=s.eligibility,
        benefit_percentage=s.benefit_percentage,
        benefit_description=s.benefit_description,
        gold_purity=s.gold_purity,
        start_date=s.start_date,
        end_date=s.end_date,
        status=s.status,
        enrolments_count=cnt,
        created_at=s.created_at,
    )


def _serialize_enrolment(e: SchemeEnrolment) -> SchemeEnrolmentOut:
    return SchemeEnrolmentOut(
        id=e.id,
        scheme_account_code=e.scheme_account_code,
        customer_id=e.customer_id,
        customer_name=e.customer.full_name if e.customer else None,
        customer_code=e.customer.customer_code if e.customer else None,
        scheme_id=e.scheme_id,
        scheme_name=e.scheme.scheme_name if e.scheme else None,
        scheme_type=e.scheme.scheme_type if e.scheme else None,
        gold_purity=e.scheme.gold_purity if e.scheme else "22K",
        benefit_percentage=e.scheme.benefit_percentage if e.scheme else Decimal("0.00"),
        enrolment_date=e.enrolment_date,
        maturity_date=e.maturity_date,
        instalment_amount=e.instalment_amount,
        total_paid=e.total_paid,
        gold_accumulated=e.gold_accumulated,
        paid_instalments=e.paid_instalments,
        outstanding_instalments=e.outstanding_instalments,
        status=e.status,
        created_at=e.created_at,
    )


@router.get("", response_model=PaginatedResponse[SchemeOut])
def list_schemes(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_permission("schemes:read")),
    db: Session = Depends(get_db),
):
    query = db.query(Scheme)
    if status_filter:
        query = query.filter(Scheme.status == status_filter)
    total = query.count()
    items = query.order_by(Scheme.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[_serialize_scheme(s, db) for s in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, ceil(total / page_size)),
    )


@router.post("", response_model=SchemeOut, status_code=201)
def create_scheme(
    payload: SchemeCreate,
    current_user: User = Depends(require_permission("schemes:write")),
    db: Session = Depends(get_db),
):
    if payload.maximum_amount < payload.minimum_amount:
        raise BadRequestException("Maximum amount must be >= minimum amount")
    max_id = db.query(func.max(Scheme.id)).scalar()
    scheme = Scheme(
        scheme_code=next_code("SCH", max_id, 4),
        scheme_name=payload.scheme_name.strip(),
        scheme_type=payload.scheme_type,
        minimum_amount=payload.minimum_amount,
        maximum_amount=payload.maximum_amount,
        duration_months=payload.duration_months,
        instalment_frequency=payload.instalment_frequency,
        number_of_instalments=payload.number_of_instalments,
        eligibility=payload.eligibility,
        benefit_percentage=payload.benefit_percentage,
        benefit_description=payload.benefit_description,
        gold_purity=payload.gold_purity,
        start_date=payload.start_date or date.today(),
        end_date=payload.end_date,
        status=payload.status,
    )
    db.add(scheme)
    db.flush()
    log_activity(
        db,
        user=current_user,
        action="Create Scheme",
        module="Schemes",
        record_id=scheme.scheme_code,
        description=f"Created scheme {scheme.scheme_name} ({scheme.scheme_code})",
    )
    db.commit()
    db.refresh(scheme)
    return _serialize_scheme(scheme, db)


@router.get("/enrolments/all", response_model=PaginatedResponse[SchemeEnrolmentOut])
def list_enrolments(
    customer_id: Optional[int] = Query(default=None),
    scheme_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    current_user: User = Depends(require_permission("schemes:read", "schemes:read_own")),
    db: Session = Depends(get_db),
):
    query = db.query(SchemeEnrolment).options(
        joinedload(SchemeEnrolment.customer), joinedload(SchemeEnrolment.scheme)
    )
    scoped_cid = get_scoped_customer_id(current_user)
    if scoped_cid is not None:
        query = query.filter(SchemeEnrolment.customer_id == scoped_cid)
    elif customer_id:
        query = query.filter(SchemeEnrolment.customer_id == customer_id)

    if scheme_id:
        query = query.filter(SchemeEnrolment.scheme_id == scheme_id)
    if status_filter:
        query = query.filter(SchemeEnrolment.status == status_filter)

    total = query.count()
    items = query.order_by(SchemeEnrolment.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[_serialize_enrolment(e) for e in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, ceil(total / page_size)),
    )


@router.get("/{scheme_id}", response_model=SchemeOut)
def get_scheme(
    scheme_id: int,
    current_user: User = Depends(require_permission("schemes:read")),
    db: Session = Depends(get_db),
):
    scheme = db.query(Scheme).filter(Scheme.id == scheme_id).first()
    if not scheme:
        raise NotFoundException("Scheme")
    return _serialize_scheme(scheme, db)


@router.put("/{scheme_id}", response_model=SchemeOut)
def update_scheme(
    scheme_id: int,
    payload: SchemeUpdate,
    current_user: User = Depends(require_permission("schemes:write")),
    db: Session = Depends(get_db),
):
    scheme = db.query(Scheme).filter(Scheme.id == scheme_id).first()
    if not scheme:
        raise NotFoundException("Scheme")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(scheme, k, v)
    db.commit()
    db.refresh(scheme)
    return _serialize_scheme(scheme, db)


@router.post("/{scheme_id}/enrolments", response_model=SchemeEnrolmentOut, status_code=201)
def enrol_customer(
    scheme_id: int,
    payload: SchemeEnrolmentCreate,
    current_user: User = Depends(require_permission("schemes:enrol")),
    db: Session = Depends(get_db),
):
    scheme = db.query(Scheme).filter(Scheme.id == scheme_id).first()
    if not scheme or scheme.status != "Active":
        raise BadRequestException("Scheme is not active")
    customer = db.query(Customer).filter(Customer.id == payload.customer_id, Customer.is_deleted == False).first()
    if not customer:
        raise NotFoundException("Customer")
    if payload.instalment_amount < scheme.minimum_amount or payload.instalment_amount > scheme.maximum_amount:
        raise BadRequestException(
            f"Instalment amount must be between INR {scheme.minimum_amount} and INR {scheme.maximum_amount}"
        )

    enrol_date = payload.enrolment_date or date.today()
    maturity_date = enrol_date + timedelta(days=30 * scheme.duration_months)
    max_id = db.query(func.max(SchemeEnrolment.id)).scalar()
    enrolment = SchemeEnrolment(
        scheme_account_code=next_code("SA", max_id, 5),
        customer_id=customer.id,
        scheme_id=scheme.id,
        enrolment_date=enrol_date,
        maturity_date=maturity_date,
        instalment_amount=payload.instalment_amount,
        total_paid=Decimal("0.00"),
        gold_accumulated=Decimal("0.0000"),
        paid_instalments=0,
        outstanding_instalments=scheme.number_of_instalments,
        status="Active",
    )
    db.add(enrolment)
    db.flush()

    if payload.pay_initial_instalment:
        _record_instalment_internal(
            db,
            enrolment=enrolment,
            scheme=scheme,
            amount=payload.instalment_amount,
            payment_method=payload.payment_method,
            simulate_success=True,
            user=current_user,
        )

    create_notification(
        db,
        title="Scheme Enrolled",
        message=f"{customer.full_name} enrolled in {scheme.scheme_name} ({enrolment.scheme_account_code}).",
        category="Scheme",
        severity="info",
        link="/schemes",
    )
    log_activity(
        db,
        user=current_user,
        action="Enrol Scheme",
        module="Schemes",
        record_id=enrolment.scheme_account_code,
        description=f"Enrolled {customer.customer_code} in {scheme.scheme_code}",
    )
    db.commit()
    db.refresh(enrolment)
    return _serialize_enrolment(enrolment)


def _record_instalment_internal(
    db: Session,
    *,
    enrolment: SchemeEnrolment,
    scheme: Scheme,
    amount: Decimal,
    payment_method: str,
    simulate_success: bool,
    user: User,
) -> SchemeInstalment:
    if enrolment.outstanding_instalments <= 0:
        raise BadRequestException("All instalments for this scheme enrolment are already paid")

    rate = get_active_rate(db, scheme.gold_purity)
    rate_val = Decimal(str(rate.rate_per_gram)) if rate else Decimal("12000.00")
    gold_credited = (Decimal(str(amount)) / rate_val).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

    payment, _ = create_payment_record(
        db,
        customer_id=enrolment.customer_id,
        payment_amount=amount,
        payment_method=payment_method,
        scheme_enrolment_id=enrolment.id,
        notes=f"Scheme instalment #{enrolment.paid_instalments + 1} for {enrolment.scheme_account_code}",
        user=user,
    )
    if simulate_success:
        simulate_payment_success(db, payment=payment, user=user)

    max_inst_id = db.query(func.max(SchemeInstalment.id)).scalar()
    inst = SchemeInstalment(
        instalment_code=next_code("INST", max_inst_id, 5),
        enrolment_id=enrolment.id,
        instalment_number=enrolment.paid_instalments + 1,
        due_date=date.today(),
        paid_date=date.today() if simulate_success else None,
        amount=amount,
        gold_rate=rate_val,
        gold_credited=gold_credited if simulate_success else Decimal("0.0000"),
        payment_id=payment.id,
        status="Paid" if simulate_success else "Pending",
    )
    db.add(inst)

    if simulate_success:
        enrolment.paid_instalments += 1
        enrolment.outstanding_instalments = max(0, enrolment.outstanding_instalments - 1)
        enrolment.total_paid = (Decimal(str(enrolment.total_paid)) + Decimal(str(amount))).quantize(Decimal("0.01"))
        enrolment.gold_accumulated = (Decimal(str(enrolment.gold_accumulated)) + gold_credited).quantize(Decimal("0.0001"))
        if enrolment.outstanding_instalments == 0:
            enrolment.status = "Matured"

    return inst


@router.get("/enrolments/{enrolment_id}/instalments", response_model=list[SchemeInstalmentOut])
def list_enrolment_instalments(
    enrolment_id: int,
    current_user: User = Depends(require_permission("schemes:read", "schemes:read_own")),
    db: Session = Depends(get_db),
):
    enrolment = db.query(SchemeEnrolment).filter(SchemeEnrolment.id == enrolment_id).first()
    if not enrolment:
        raise NotFoundException("Scheme Enrolment")
    scoped_cid = get_scoped_customer_id(current_user)
    if scoped_cid is not None and enrolment.customer_id != scoped_cid:
        raise ForbiddenException("Access denied")
    return (
        db.query(SchemeInstalment)
        .filter(SchemeInstalment.enrolment_id == enrolment_id)
        .order_by(SchemeInstalment.instalment_number.asc())
        .all()
    )


@router.post("/enrolments/{enrolment_id}/instalments", response_model=SchemeInstalmentOut, status_code=201)
def record_instalment(
    enrolment_id: int,
    payload: SchemeInstalmentCreate,
    current_user: User = Depends(require_permission("schemes:enrol", "payments:write")),
    db: Session = Depends(get_db),
):
    enrolment = (
        db.query(SchemeEnrolment)
        .options(joinedload(SchemeEnrolment.scheme))
        .filter(SchemeEnrolment.id == enrolment_id)
        .first()
    )
    if not enrolment:
        raise NotFoundException("Scheme Enrolment")
    if enrolment.status not in {"Active"}:
        raise BadRequestException(f"Enrolment {enrolment.scheme_account_code} is {enrolment.status}")

    amt = payload.amount or enrolment.instalment_amount
    inst = _record_instalment_internal(
        db,
        enrolment=enrolment,
        scheme=enrolment.scheme,
        amount=amt,
        payment_method=payload.payment_method,
        simulate_success=payload.simulate_success,
        user=current_user,
    )
    log_activity(
        db,
        user=current_user,
        action="Record Instalment",
        module="Schemes",
        record_id=enrolment.scheme_account_code,
        description=f"Recorded instalment #{inst.instalment_number} ({amt}) for {enrolment.scheme_account_code}",
    )
    db.commit()
    db.refresh(inst)
    return inst


@router.post("/enrolments/{enrolment_id}/redeem", response_model=SchemeEnrolmentOut)
def redeem_scheme_enrolment(
    enrolment_id: int,
    current_user: User = Depends(require_permission("schemes:redeem")),
    db: Session = Depends(get_db),
):
    enrolment = (
        db.query(SchemeEnrolment)
        .options(joinedload(SchemeEnrolment.customer), joinedload(SchemeEnrolment.scheme))
        .filter(SchemeEnrolment.id == enrolment_id)
        .first()
    )
    if not enrolment:
        raise NotFoundException("Scheme Enrolment")
    if enrolment.status not in {"Matured", "Active"}:
        raise BadRequestException(f"Cannot redeem enrolment in {enrolment.status} status")
    enrolment.status = "Completed"
    log_activity(
        db,
        user=current_user,
        action="Redeem Scheme",
        module="Schemes",
        record_id=enrolment.scheme_account_code,
        description=f"Processed scheme redemption for {enrolment.scheme_account_code}",
    )
    db.commit()
    db.refresh(enrolment)
    return _serialize_enrolment(enrolment)


@router.get("/enrolments/{enrolment_id}/statement/pdf")
def download_scheme_statement_pdf(
    enrolment_id: int,
    current_user: User = Depends(require_permission("schemes:read", "schemes:read_own")),
    db: Session = Depends(get_db),
):
    enrolment = (
        db.query(SchemeEnrolment)
        .options(joinedload(SchemeEnrolment.customer), joinedload(SchemeEnrolment.scheme))
        .filter(SchemeEnrolment.id == enrolment_id)
        .first()
    )
    if not enrolment:
        raise NotFoundException("Scheme Enrolment")
    scoped_cid = get_scoped_customer_id(current_user)
    if scoped_cid is not None and enrolment.customer_id != scoped_cid:
        raise ForbiddenException("Access denied")

    instalments = (
        db.query(SchemeInstalment)
        .filter(SchemeInstalment.enrolment_id == enrolment_id)
        .order_by(SchemeInstalment.instalment_number.asc())
        .all()
    )
    pdf_bytes = build_pdf_document(
        title="Savings Scheme Statement",
        subtitle=f"{enrolment.scheme.scheme_name} — {enrolment.scheme_account_code}",
        meta_rows=[
            ("Customer", f"{enrolment.customer.full_name} ({enrolment.customer.customer_code})"),
            ("Enrolment Date", format_date_in(enrolment.enrolment_date)),
            ("Maturity Date", format_date_in(enrolment.maturity_date)),
            ("Total Paid", format_inr(enrolment.total_paid)),
            ("Gold Accumulated", format_grams(enrolment.gold_accumulated)),
            ("Status", enrolment.status),
        ],
        table_headers=["#", "Code", "Paid Date", "Amount", "Rate/g", "Gold Credited", "Status"],
        table_rows=[
            [
                str(i.instalment_number),
                i.instalment_code,
                format_date_in(i.paid_date),
                format_inr(i.amount),
                format_inr(i.gold_rate),
                format_grams(i.gold_credited),
                i.status,
            ]
            for i in instalments
        ],
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=scheme_{enrolment.scheme_account_code}.pdf"},
    )
