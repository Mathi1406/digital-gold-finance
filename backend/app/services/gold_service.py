from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestException
from app.models.auth import User
from app.models.gold import GoldAccount, GoldRate, GoldTransaction
from app.services.audit_service import create_notification, log_activity, log_audit
from app.utils.formatters import next_code


DEBIT_TYPES = {"Debit", "Redemption", "Transfer Out"}
CREDIT_TYPES = {"Purchase", "Credit", "Transfer In", "Scheme Credit"}


def get_active_rate(db: Session, purity: str) -> Optional[GoldRate]:
    today = date.today()
    rate = (
        db.query(GoldRate)
        .filter(
            GoldRate.purity == purity,
            GoldRate.status == "Active",
            GoldRate.effective_date <= today,
        )
        .order_by(GoldRate.effective_date.desc(), GoldRate.effective_time.desc(), GoldRate.id.desc())
        .first()
    )
    if not rate:
        rate = (
            db.query(GoldRate)
            .filter(GoldRate.purity == purity, GoldRate.status == "Active")
            .order_by(GoldRate.id.desc())
            .first()
        )
    return rate


def record_gold_transaction(
    db: Session,
    *,
    account: GoldAccount,
    transaction_type: str,
    grams: Decimal,
    rate_per_gram: Decimal = Decimal("0.00"),
    amount: Optional[Decimal] = None,
    description: Optional[str] = None,
    order_id: Optional[int] = None,
    reference_transaction_id: Optional[int] = None,
    user: Optional[User] = None,
    allow_adjustment_sign: bool = False,
) -> GoldTransaction:
    if account.account_status != "Active":
        raise BadRequestException(f"Gold account {account.account_number} is {account.account_status} and cannot transact")

    grams_q = Decimal(str(grams)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    if grams_q <= Decimal("0") and not allow_adjustment_sign:
        raise BadRequestException("Transaction grams must be greater than zero")

    balance_before = Decimal(str(account.current_balance)).quantize(Decimal("0.0001"))

    if transaction_type in DEBIT_TYPES:
        if balance_before < grams_q:
            raise BadRequestException(
                f"Insufficient gold balance in {account.account_number}: available {balance_before} g, requested {grams_q} g"
            )
        balance_after = (balance_before - grams_q).quantize(Decimal("0.0001"))
        if transaction_type == "Redemption":
            account.total_redeemed_gold = (Decimal(str(account.total_redeemed_gold)) + grams_q).quantize(Decimal("0.0001"))
    elif transaction_type in CREDIT_TYPES or transaction_type in {"Reversal", "Adjustment"}:
        balance_after = (balance_before + grams_q).quantize(Decimal("0.0001"))
        if balance_after < Decimal("0"):
            raise BadRequestException("Adjustment would result in a negative gold balance")
        if transaction_type == "Purchase":
            account.total_purchased_gold = (Decimal(str(account.total_purchased_gold)) + grams_q).quantize(Decimal("0.0001"))
    else:
        raise BadRequestException(f"Unsupported transaction type: {transaction_type}")

    rate_q = Decimal(str(rate_per_gram or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    calc_amount = (
        Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if amount is not None
        else (grams_q * rate_q).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    )

    account.current_balance = balance_after
    max_id = db.query(func.max(GoldTransaction.id)).scalar()
    txn = GoldTransaction(
        transaction_code=next_code("TXN", max_id, 6),
        gold_account_id=account.id,
        transaction_type=transaction_type,
        grams=grams_q,
        rate_per_gram=rate_q,
        amount=calc_amount,
        balance_before=balance_before,
        balance_after=balance_after,
        reference_transaction_id=reference_transaction_id,
        order_id=order_id,
        description=description or f"{transaction_type} of {grams_q} g",
        transaction_date=datetime.now(timezone.utc),
        created_by_user_id=user.id if user else None,
    )
    db.add(txn)
    db.flush()

    log_activity(
        db,
        user=user,
        action=transaction_type,
        module="Gold Accounts",
        record_id=txn.transaction_code,
        description=f"{transaction_type} {grams_q} g on account {account.account_number} (bal: {balance_after} g)",
    )
    log_audit(
        db,
        user=user,
        action=f"GOLD_{transaction_type.upper().replace(' ', '_')}",
        entity_type="gold_account",
        entity_id=account.id,
        before_state={"balance": str(balance_before)},
        after_state={"balance": str(balance_after), "txn": txn.transaction_code},
    )
    return txn


def transfer_gold(
    db: Session,
    *,
    from_account: GoldAccount,
    to_account: GoldAccount,
    grams: Decimal,
    user: Optional[User] = None,
    description: Optional[str] = None,
) -> tuple[GoldTransaction, GoldTransaction]:
    if from_account.id == to_account.id:
        raise BadRequestException("Source and destination gold accounts must be different")
    if from_account.gold_purity != to_account.gold_purity:
        raise BadRequestException(
            f"Purity mismatch: cannot transfer between {from_account.gold_purity} and {to_account.gold_purity} accounts"
        )
    rate = get_active_rate(db, from_account.gold_purity)
    rate_val = rate.rate_per_gram if rate else Decimal("0.00")

    out_txn = record_gold_transaction(
        db,
        account=from_account,
        transaction_type="Transfer Out",
        grams=grams,
        rate_per_gram=rate_val,
        description=description or f"Transfer to {to_account.account_number}",
        user=user,
    )
    in_txn = record_gold_transaction(
        db,
        account=to_account,
        transaction_type="Transfer In",
        grams=grams,
        rate_per_gram=rate_val,
        description=description or f"Transfer from {from_account.account_number}",
        reference_transaction_id=out_txn.id,
        user=user,
    )
    create_notification(
        db,
        title="Gold Transfer Completed",
        message=f"Transferred {grams} g ({from_account.gold_purity}) from {from_account.account_number} to {to_account.account_number}.",
        category="Gold Account",
        severity="info",
    )
    return out_txn, in_txn
