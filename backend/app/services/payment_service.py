from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestException
from app.models.auth import User
from app.models.commerce import Order, Payment
from app.models.gold import GoldAccount
from app.services.audit_service import create_notification, log_activity, log_audit
from app.services.gold_service import record_gold_transaction
from app.utils.formatters import next_code


def create_payment_record(
    db: Session,
    *,
    customer_id: int,
    payment_amount: Decimal,
    payment_method: str,
    order_id: Optional[int] = None,
    gold_account_id: Optional[int] = None,
    scheme_enrolment_id: Optional[int] = None,
    transaction_reference: Optional[str] = None,
    idempotency_key: Optional[str] = None,
    notes: Optional[str] = None,
    user: Optional[User] = None,
) -> tuple[Payment, bool]:
    """Returns (payment, created_new). Enforces idempotency_key."""
    if idempotency_key:
        existing = db.query(Payment).filter(Payment.idempotency_key == idempotency_key).first()
        if existing:
            return existing, False

    max_id = db.query(func.max(Payment.id)).scalar()
    payment = Payment(
        payment_code=next_code("PAY", max_id, 5),
        receipt_number=next_code("RCPT", max_id, 6),
        idempotency_key=idempotency_key,
        customer_id=customer_id,
        order_id=order_id,
        gold_account_id=gold_account_id,
        scheme_enrolment_id=scheme_enrolment_id,
        payment_date=datetime.now(timezone.utc),
        payment_amount=Decimal(str(payment_amount)).quantize(Decimal("0.01")),
        payment_method=payment_method,
        transaction_reference=transaction_reference or f"SIM-{next_code('REF', max_id, 6)}",
        payment_status="Pending",
        collected_by_user_id=user.id if user else None,
        notes=notes,
    )
    db.add(payment)
    db.flush()

    log_activity(
        db,
        user=user,
        action="Create Payment",
        module="Payments",
        record_id=payment.payment_code,
        description=f"Recorded simulated payment {payment.payment_code} for {payment.payment_amount} ({payment_method})",
    )
    return payment, True


def simulate_payment_success(
    db: Session,
    *,
    payment: Payment,
    user: Optional[User] = None,
    transaction_reference: Optional[str] = None,
    notes: Optional[str] = None,
) -> Payment:
    """Idempotent payment success simulation. Credits gold/updates order exactly once."""
    if payment.payment_status == "Successful":
        return payment
    if payment.payment_status == "Reversed":
        raise BadRequestException("Reversed payments cannot be marked successful")

    payment.payment_status = "Successful"
    if transaction_reference:
        payment.transaction_reference = transaction_reference
    if notes:
        payment.notes = notes

    if payment.order_id:
        order = db.query(Order).filter(Order.id == payment.order_id).first()
        if order:
            order.payment_status = "Paid"
            if order.order_type == "Digital Gold Purchase" and order.order_status in {"Pending", "Confirmed", "Processing"}:
                if order.gold_account_id and order.gold_weight > Decimal("0"):
                    account = db.query(GoldAccount).filter(GoldAccount.id == order.gold_account_id).first()
                    if account:
                        record_gold_transaction(
                            db,
                            account=account,
                            transaction_type="Purchase",
                            grams=order.gold_weight,
                            rate_per_gram=order.gold_rate,
                            amount=order.total_amount,
                            order_id=order.id,
                            description=f"Digital Gold Purchase via Order {order.order_code} ({payment.receipt_number})",
                            user=user,
                        )
                order.order_status = "Completed"
            elif order.order_status == "Pending":
                order.order_status = "Confirmed"

    elif payment.gold_account_id and not payment.scheme_enrolment_id:
        # Direct top-up if not linked to an order or scheme
        account = db.query(GoldAccount).filter(GoldAccount.id == payment.gold_account_id).first()
        if account:
            from app.services.gold_service import get_active_rate
            rate = get_active_rate(db, account.gold_purity)
            if rate and rate.rate_per_gram > Decimal("0"):
                grams = (payment.payment_amount / rate.rate_per_gram).quantize(Decimal("0.0001"))
                record_gold_transaction(
                    db,
                    account=account,
                    transaction_type="Purchase",
                    grams=grams,
                    rate_per_gram=rate.rate_per_gram,
                    amount=payment.payment_amount,
                    description=f"Simulated payment credit ({payment.receipt_number})",
                    user=user,
                )

    create_notification(
        db,
        title="Payment Successful",
        message=f"Simulated payment {payment.payment_code} ({payment.receipt_number}) succeeded for INR {payment.payment_amount}.",
        category="Payment",
        severity="success",
        link=f"/payments/{payment.id}",
    )
    log_activity(
        db,
        user=user,
        action="Simulate Payment Success",
        module="Payments",
        record_id=payment.payment_code,
        description=f"Payment {payment.payment_code} marked Successful (Receipt {payment.receipt_number})",
    )
    log_audit(
        db,
        user=user,
        action="PAYMENT_SUCCESS",
        entity_type="payment",
        entity_id=payment.id,
        after_state={"status": "Successful", "amount": str(payment.payment_amount)},
    )
    return payment


def simulate_payment_failure(
    db: Session,
    *,
    payment: Payment,
    user: Optional[User] = None,
    notes: Optional[str] = None,
) -> Payment:
    if payment.payment_status == "Successful":
        raise BadRequestException("Cannot fail an already successful payment")
    payment.payment_status = "Failed"
    if notes:
        payment.notes = notes
    if payment.order_id:
        order = db.query(Order).filter(Order.id == payment.order_id).first()
        if order and order.payment_status != "Paid":
            order.payment_status = "Failed"

    create_notification(
        db,
        title="Payment Failed",
        message=f"Simulated payment {payment.payment_code} failed for INR {payment.payment_amount}.",
        category="Payment",
        severity="danger",
        link=f"/payments/{payment.id}",
    )
    log_activity(
        db,
        user=user,
        action="Simulate Payment Failure",
        module="Payments",
        record_id=payment.payment_code,
        description=f"Payment {payment.payment_code} marked Failed",
    )
    return payment
