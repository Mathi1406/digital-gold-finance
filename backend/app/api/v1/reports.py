import csv
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from io import StringIO
from typing import Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models.auth import User
from app.models.commerce import Order, Payment
from app.models.customer import Customer
from app.models.gold import GoldAccount, GoldTransaction
from app.models.scheme import Scheme, SchemeEnrolment, SchemeInstalment
from app.models.system import ActivityLog
from app.permissions.rbac import get_scoped_customer_id, require_permission
from app.services.gold_service import get_active_rate
from app.utils.formatters import format_date_in, format_grams, format_inr
from app.utils.pdf_generator import build_pdf_document

router = APIRouter(prefix="/reports", tags=["Reports & Dashboard"])


def _resolve_date_range(
    preset: str,
    start_date: Optional[date],
    end_date: Optional[date],
) -> tuple[date, date]:
    today = date.today()
    if preset == "today":
        return today, today
    if preset == "7d":
        return today - timedelta(days=6), today
    if preset == "30d":
        return today - timedelta(days=29), today
    if preset == "month":
        return today.replace(day=1), today
    if preset == "custom" and start_date and end_date:
        return start_date, end_date
    return today - timedelta(days=365), today


@router.get("/dashboard")
def get_dashboard(
    preset: str = Query(default="all"),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    current_user: User = Depends(require_permission("dashboard:read")),
    db: Session = Depends(get_db),
):
    d_start, d_end = _resolve_date_range(preset, start_date, end_date)
    dt_start = datetime.combine(d_start, datetime.min.time(), tzinfo=timezone.utc)
    dt_end = datetime.combine(d_end, datetime.max.time(), tzinfo=timezone.utc)

    scoped_cid = get_scoped_customer_id(current_user)

    # Customers
    cust_q = db.query(Customer).filter(Customer.is_deleted == False)
    if scoped_cid is not None:
        cust_q = cust_q.filter(Customer.id == scoped_cid)
    total_customers = cust_q.count()
    active_customers = cust_q.filter(Customer.customer_status == "Active").count()

    # Gold accounts
    acc_q = db.query(GoldAccount)
    if scoped_cid is not None:
        acc_q = acc_q.filter(GoldAccount.customer_id == scoped_cid)
    total_gold_accounts = acc_q.count()
    total_gold_balance = acc_q.with_entities(func.coalesce(func.sum(GoldAccount.current_balance), 0)).scalar() or Decimal("0")

    # Payments within date range
    pay_q = db.query(Payment).filter(Payment.payment_date >= dt_start, Payment.payment_date <= dt_end)
    if scoped_cid is not None:
        pay_q = pay_q.filter(Payment.customer_id == scoped_cid)
    total_payments = pay_q.count()
    total_collection = (
        pay_q.filter(Payment.payment_status == "Successful")
        .with_entities(func.coalesce(func.sum(Payment.payment_amount), 0))
        .scalar()
        or Decimal("0")
    )
    pending_payments = pay_q.filter(Payment.payment_status == "Pending").count()

    # Schemes
    if scoped_cid is not None:
        total_active_schemes = (
            db.query(SchemeEnrolment)
            .filter(SchemeEnrolment.customer_id == scoped_cid, SchemeEnrolment.status == "Active")
            .count()
        )
    else:
        total_active_schemes = db.query(Scheme).filter(Scheme.status == "Active").count()

    # Orders within date range
    ord_q = db.query(Order).filter(Order.order_date >= dt_start, Order.order_date <= dt_end)
    if scoped_cid is not None:
        ord_q = ord_q.filter(Order.customer_id == scoped_cid)
    pending_orders = ord_q.filter(Order.order_status.in_(["Draft", "Pending", "Confirmed", "Processing"])).count()
    completed_orders = ord_q.filter(Order.order_status == "Completed").count()

    # Charts (6 datasets)
    all_customers = cust_q.filter(Customer.registration_date >= d_start, Customer.registration_date <= d_end).all()
    reg_by_month: dict[str, int] = defaultdict(int)
    for c in all_customers:
        reg_by_month[c.registration_date.strftime("%Y-%m")] += 1
    monthly_registrations = [{"month": k, "count": v} for k, v in sorted(reg_by_month.items())]

    all_payments = pay_q.all()
    coll_by_month: dict[str, float] = defaultdict(float)
    for p in all_payments:
        if p.payment_status == "Successful":
            coll_by_month[p.payment_date.strftime("%Y-%m")] += float(p.payment_amount)
    monthly_collections = [{"month": k, "amount": round(v, 2)} for k, v in sorted(coll_by_month.items())]

    txn_q = db.query(GoldTransaction).filter(
        GoldTransaction.transaction_date >= dt_start, GoldTransaction.transaction_date <= dt_end
    )
    if scoped_cid is not None:
        txn_q = txn_q.join(GoldAccount).filter(GoldAccount.customer_id == scoped_cid)
    txns_list = txn_q.all()
    gold_by_month: dict[str, float] = defaultdict(float)
    for t in txns_list:
        key = t.transaction_date.strftime("%Y-%m")
        if t.transaction_type in {"Purchase", "Credit", "Transfer In", "Scheme Credit"}:
            gold_by_month[key] += float(t.grams)
        elif t.transaction_type in {"Debit", "Redemption", "Transfer Out"}:
            gold_by_month[key] -= float(t.grams)
    gold_accumulation_trend = [{"month": k, "grams": round(v, 4)} for k, v in sorted(gold_by_month.items())]

    ord_status_rows = (
        ord_q.with_entities(Order.order_status, func.count(Order.id))
        .group_by(Order.order_status)
        .all()
    )
    order_status_distribution = [{"status": s, "count": c} for s, c in ord_status_rows]

    scheme_perf_rows = (
        db.query(
            Scheme.scheme_name,
            func.count(SchemeEnrolment.id),
            func.coalesce(func.sum(SchemeEnrolment.total_paid), 0),
        )
        .outerjoin(SchemeEnrolment, Scheme.id == SchemeEnrolment.scheme_id)
        .group_by(Scheme.id, Scheme.scheme_name)
        .all()
    )
    scheme_performance = [
        {"scheme_name": name, "enrolments": cnt, "total_paid": float(amt)}
        for name, cnt, amt in scheme_perf_rows
    ]

    rev_by_month: dict[str, dict[str, float]] = defaultdict(lambda: {"orders": 0.0, "collections": 0.0})
    for o in ord_q.filter(Order.order_status != "Cancelled").all():
        rev_by_month[o.order_date.strftime("%Y-%m")]["orders"] += float(o.total_amount)
    for p in all_payments:
        if p.payment_status == "Successful":
            rev_by_month[p.payment_date.strftime("%Y-%m")]["collections"] += float(p.payment_amount)
    revenue_overview = [
        {"month": k, "orders": round(v["orders"], 2), "collections": round(v["collections"], 2)}
        for k, v in sorted(rev_by_month.items())
    ]

    # Today's demo gold rates
    today_rates = {}
    for purity in ("24K", "22K", "18K", "Silver"):
        r = get_active_rate(db, purity)
        if r:
            today_rates[purity] = float(r.rate_per_gram)

    # Recent sections
    recent_customers = [
        {
            "id": c.id,
            "customer_code": c.customer_code,
            "full_name": c.full_name,
            "city": c.city,
            "registration_date": c.registration_date.isoformat(),
            "kyc_status": c.kyc_status,
        }
        for c in cust_q.order_by(Customer.id.desc()).limit(5).all()
    ]
    recent_transactions = [
        {
            "id": t.id,
            "transaction_code": t.transaction_code,
            "transaction_type": t.transaction_type,
            "grams": float(t.grams),
            "amount": float(t.amount),
            "transaction_date": t.transaction_date.isoformat(),
        }
        for t in txn_q.order_by(GoldTransaction.id.desc()).limit(5).all()
    ]
    recent_orders = [
        {
            "id": o.id,
            "order_code": o.order_code,
            "customer_name": o.customer.full_name if o.customer else "",
            "order_type": o.order_type,
            "total_amount": float(o.total_amount),
            "order_status": o.order_status,
        }
        for o in ord_q.options(joinedload(Order.customer)).order_by(Order.id.desc()).limit(5).all()
    ]
    pending_payment_alerts = [
        {
            "id": p.id,
            "payment_code": p.payment_code,
            "customer_name": p.customer.full_name if p.customer else "",
            "payment_amount": float(p.payment_amount),
            "payment_method": p.payment_method,
        }
        for p in pay_q.options(joinedload(Payment.customer))
        .filter(Payment.payment_status == "Pending")
        .order_by(Payment.id.desc())
        .limit(5)
        .all()
    ]

    enr_q = db.query(SchemeEnrolment).options(joinedload(SchemeEnrolment.customer), joinedload(SchemeEnrolment.scheme))
    if scoped_cid is not None:
        enr_q = enr_q.filter(SchemeEnrolment.customer_id == scoped_cid)
    upcoming_maturities = [
        {
            "id": e.id,
            "scheme_account_code": e.scheme_account_code,
            "customer_name": e.customer.full_name if e.customer else "",
            "scheme_name": e.scheme.scheme_name if e.scheme else "",
            "maturity_date": e.maturity_date.isoformat(),
            "gold_accumulated": float(e.gold_accumulated),
        }
        for e in enr_q.filter(SchemeEnrolment.status == "Active").order_by(SchemeEnrolment.maturity_date.asc()).limit(5).all()
    ]

    recent_activities = [
        {
            "id": a.id,
            "action": a.action,
            "module": a.module,
            "description": a.description,
            "user_email": a.user_email,
            "created_at": a.created_at.isoformat(),
        }
        for a in db.query(ActivityLog).order_by(ActivityLog.id.desc()).limit(6).all()
    ]

    return {
        "date_range": {"preset": preset, "start_date": d_start.isoformat(), "end_date": d_end.isoformat()},
        "kpis": {
            "total_customers": total_customers,
            "active_customers": active_customers,
            "total_gold_accounts": total_gold_accounts,
            "total_gold_balance_grams": float(Decimal(str(total_gold_balance)).quantize(Decimal("0.0001"))),
            "total_collection": float(Decimal(str(total_collection)).quantize(Decimal("0.01"))),
            "total_payments": total_payments,
            "pending_payments": pending_payments,
            "total_active_schemes": total_active_schemes,
            "pending_orders": pending_orders,
            "completed_orders": completed_orders,
        },
        "today_gold_rates": today_rates,
        "charts": {
            "monthly_registrations": monthly_registrations,
            "monthly_collections": monthly_collections,
            "gold_accumulation_trend": gold_accumulation_trend,
            "order_status_distribution": order_status_distribution,
            "scheme_performance": scheme_performance,
            "revenue_overview": revenue_overview,
        },
        "sections": {
            "recent_customers": recent_customers,
            "recent_transactions": recent_transactions,
            "recent_orders": recent_orders,
            "pending_payment_alerts": pending_payment_alerts,
            "upcoming_maturities": upcoming_maturities,
            "recent_activities": recent_activities,
        },
    }


@router.get("/customers")
def customer_report(
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    kyc_status: Optional[str] = Query(default=None),
    current_user: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
):
    q = db.query(Customer).options(joinedload(Customer.gold_accounts)).filter(Customer.is_deleted == False)
    if start_date:
        q = q.filter(Customer.registration_date >= start_date)
    if end_date:
        q = q.filter(Customer.registration_date <= end_date)
    if kyc_status:
        q = q.filter(Customer.kyc_status == kyc_status)
    rows = q.order_by(Customer.id.desc()).all()
    return {
        "summary": {
            "total": len(rows),
            "active": sum(1 for c in rows if c.customer_status == "Active"),
            "inactive": sum(1 for c in rows if c.customer_status != "Active"),
            "kyc_verified": sum(1 for c in rows if c.kyc_status == "Verified"),
        },
        "items": [
            {
                "customer_code": c.customer_code,
                "full_name": c.full_name,
                "city": c.city,
                "registration_date": c.registration_date.isoformat(),
                "kyc_status": c.kyc_status,
                "customer_status": c.customer_status,
                "gold_balance": float(sum((Decimal(str(a.current_balance)) for a in c.gold_accounts), Decimal("0"))),
            }
            for c in rows
        ],
    }


@router.get("/gold")
def gold_report(
    purity: Optional[str] = Query(default=None),
    current_user: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
):
    acc_q = db.query(GoldAccount).options(joinedload(GoldAccount.customer))
    if purity:
        acc_q = acc_q.filter(GoldAccount.gold_purity == purity)
    accounts = acc_q.order_by(GoldAccount.current_balance.desc()).all()
    total_bal = sum((Decimal(str(a.current_balance)) for a in accounts), Decimal("0"))
    total_purchased = sum((Decimal(str(a.total_purchased_gold)) for a in accounts), Decimal("0"))
    total_redeemed = sum((Decimal(str(a.total_redeemed_gold)) for a in accounts), Decimal("0"))
    return {
        "summary": {
            "total_accounts": len(accounts),
            "total_balance_grams": float(total_bal),
            "total_purchased_grams": float(total_purchased),
            "total_redeemed_grams": float(total_redeemed),
        },
        "items": [
            {
                "account_number": a.account_number,
                "customer_name": a.customer.full_name if a.customer else "",
                "gold_purity": a.gold_purity,
                "current_balance": float(a.current_balance),
                "total_purchased_gold": float(a.total_purchased_gold),
                "total_redeemed_gold": float(a.total_redeemed_gold),
                "account_status": a.account_status,
            }
            for a in accounts
        ],
    }


@router.get("/payments")
def payments_report(
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    payment_method: Optional[str] = Query(default=None),
    payment_status: Optional[str] = Query(default=None),
    current_user: User = Depends(require_permission("reports:finance", "reports:read")),
    db: Session = Depends(get_db),
):
    q = db.query(Payment).options(joinedload(Payment.customer))
    if start_date:
        q = q.filter(Payment.payment_date >= datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc))
    if end_date:
        q = q.filter(Payment.payment_date <= datetime.combine(end_date, datetime.max.time(), tzinfo=timezone.utc))
    if payment_method:
        q = q.filter(Payment.payment_method == payment_method)
    if payment_status:
        q = q.filter(Payment.payment_status == payment_status)
    rows = q.order_by(Payment.id.desc()).all()

    by_method: dict[str, float] = defaultdict(float)
    for p in rows:
        if p.payment_status == "Successful":
            by_method[p.payment_method] += float(p.payment_amount)

    return {
        "summary": {
            "total_count": len(rows),
            "successful_amount": float(sum((Decimal(str(p.payment_amount)) for p in rows if p.payment_status == "Successful"), Decimal("0"))),
            "pending_count": sum(1 for p in rows if p.payment_status == "Pending"),
            "failed_count": sum(1 for p in rows if p.payment_status == "Failed"),
            "by_method": [{"method": k, "amount": round(v, 2)} for k, v in by_method.items()],
        },
        "items": [
            {
                "payment_code": p.payment_code,
                "receipt_number": p.receipt_number,
                "customer_name": p.customer.full_name if p.customer else "",
                "payment_date": p.payment_date.isoformat(),
                "payment_method": p.payment_method,
                "payment_amount": float(p.payment_amount),
                "payment_status": p.payment_status,
                "is_reconciled": p.is_reconciled,
            }
            for p in rows
        ],
    }


@router.get("/orders")
def orders_report(
    order_status: Optional[str] = Query(default=None),
    current_user: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
):
    q = db.query(Order).options(joinedload(Order.customer))
    if order_status:
        q = q.filter(Order.order_status == order_status)
    rows = q.order_by(Order.id.desc()).all()
    return {
        "summary": {
            "total_orders": len(rows),
            "completed_orders": sum(1 for o in rows if o.order_status == "Completed"),
            "pending_orders": sum(1 for o in rows if o.order_status in {"Pending", "Confirmed", "Processing"}),
            "cancelled_orders": sum(1 for o in rows if o.order_status == "Cancelled"),
            "total_value": float(sum((Decimal(str(o.total_amount)) for o in rows if o.order_status != "Cancelled"), Decimal("0"))),
        },
        "items": [
            {
                "order_code": o.order_code,
                "customer_name": o.customer.full_name if o.customer else "",
                "order_type": o.order_type,
                "gold_weight": float(o.gold_weight),
                "total_amount": float(o.total_amount),
                "order_status": o.order_status,
                "order_date": o.order_date.isoformat(),
            }
            for o in rows
        ],
    }


@router.get("/schemes")
def schemes_report(
    current_user: User = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
):
    enrolments = db.query(SchemeEnrolment).options(joinedload(SchemeEnrolment.customer), joinedload(SchemeEnrolment.scheme)).all()
    return {
        "summary": {
            "total_enrolments": len(enrolments),
            "active": sum(1 for e in enrolments if e.status == "Active"),
            "matured": sum(1 for e in enrolments if e.status == "Matured"),
            "total_collected": float(sum((Decimal(str(e.total_paid)) for e in enrolments), Decimal("0"))),
            "total_gold_accumulated": float(sum((Decimal(str(e.gold_accumulated)) for e in enrolments), Decimal("0"))),
        },
        "items": [
            {
                "scheme_account_code": e.scheme_account_code,
                "customer_name": e.customer.full_name if e.customer else "",
                "scheme_name": e.scheme.scheme_name if e.scheme else "",
                "total_paid": float(e.total_paid),
                "gold_accumulated": float(e.gold_accumulated),
                "maturity_date": e.maturity_date.isoformat(),
                "status": e.status,
            }
            for e in enrolments
        ],
    }


@router.get("/export/{report_type}/csv")
def export_report_csv(
    report_type: str,
    current_user: User = Depends(require_permission("reports:read", "reports:finance")),
    db: Session = Depends(get_db),
):
    buf = StringIO()
    writer = csv.writer(buf)
    if report_type == "payments":
        data = payments_report(start_date=None, end_date=None, payment_method=None, payment_status=None, current_user=current_user, db=db)["items"]
        writer.writerow(["Payment ID", "Receipt", "Customer", "Date", "Method", "Amount", "Status", "Reconciled"])
        for r in data:
            writer.writerow([r["payment_code"], r["receipt_number"], r["customer_name"], r["payment_date"], r["payment_method"], r["payment_amount"], r["payment_status"], r["is_reconciled"]])
    elif report_type == "gold":
        data = gold_report(purity=None, current_user=current_user, db=db)["items"]
        writer.writerow(["Account", "Customer", "Purity", "Balance (g)", "Purchased (g)", "Redeemed (g)", "Status"])
        for r in data:
            writer.writerow([r["account_number"], r["customer_name"], r["gold_purity"], r["current_balance"], r["total_purchased_gold"], r["total_redeemed_gold"], r["account_status"]])
    elif report_type == "orders":
        data = orders_report(order_status=None, current_user=current_user, db=db)["items"]
        writer.writerow(["Order ID", "Customer", "Type", "Weight (g)", "Total (INR)", "Status", "Date"])
        for r in data:
            writer.writerow([r["order_code"], r["customer_name"], r["order_type"], r["gold_weight"], r["total_amount"], r["order_status"], r["order_date"]])
    elif report_type == "schemes":
        data = schemes_report(current_user=current_user, db=db)["items"]
        writer.writerow(["Scheme Account", "Customer", "Scheme", "Total Paid", "Gold (g)", "Maturity", "Status"])
        for r in data:
            writer.writerow([r["scheme_account_code"], r["customer_name"], r["scheme_name"], r["total_paid"], r["gold_accumulated"], r["maturity_date"], r["status"]])
    else:
        data = customer_report(start_date=None, end_date=None, kyc_status=None, current_user=current_user, db=db)["items"]
        writer.writerow(["Customer ID", "Name", "City", "Reg Date", "KYC", "Status", "Gold (g)"])
        for r in data:
            writer.writerow([r["customer_code"], r["full_name"], r["city"], r["registration_date"], r["kyc_status"], r["customer_status"], r["gold_balance"]])

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={report_type}_report.csv"},
    )


@router.get("/export/{report_type}/pdf")
def export_report_pdf(
    report_type: str,
    current_user: User = Depends(require_permission("reports:read", "reports:finance")),
    db: Session = Depends(get_db),
):
    if report_type == "payments":
        rep = payments_report(start_date=None, end_date=None, payment_method=None, payment_status=None, current_user=current_user, db=db)
        headers = ["Payment", "Receipt", "Customer", "Method", "Amount", "Status"]
        rows = [[r["payment_code"], r["receipt_number"], r["customer_name"], r["payment_method"], format_inr(r["payment_amount"]), r["payment_status"]] for r in rep["items"][:60]]
        meta = [("Total Payments", str(rep["summary"]["total_count"])), ("Successful Total", format_inr(rep["summary"]["successful_amount"]))]
    elif report_type == "gold":
        rep = gold_report(purity=None, current_user=current_user, db=db)
        headers = ["Account", "Customer", "Purity", "Balance", "Status"]
        rows = [[r["account_number"], r["customer_name"], r["gold_purity"], format_grams(r["current_balance"]), r["account_status"]] for r in rep["items"][:60]]
        meta = [("Total Accounts", str(rep["summary"]["total_accounts"])), ("Total Gold", format_grams(rep["summary"]["total_balance_grams"]))]
    else:
        rep = orders_report(order_status=None, current_user=current_user, db=db)
        headers = ["Order", "Customer", "Type", "Weight", "Amount", "Status"]
        rows = [[r["order_code"], r["customer_name"], r["order_type"], format_grams(r["gold_weight"]), format_inr(r["total_amount"]), r["order_status"]] for r in rep["items"][:60]]
        meta = [("Total Orders", str(rep["summary"]["total_orders"])), ("Total Value", format_inr(rep["summary"]["total_value"]))]

    pdf_bytes = build_pdf_document(
        title=f"{report_type.title()} Report",
        subtitle=f"Generated on {format_date_in(date.today())} — DEMO DATA",
        meta_rows=meta,
        table_headers=headers,
        table_rows=rows,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={report_type}_report.pdf"},
    )
