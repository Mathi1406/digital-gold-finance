from decimal import Decimal, ROUND_HALF_UP
from typing import Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestException, ForbiddenException
from app.models.auth import User
from app.models.digital_gold_ext import (
    CompanyGoldPolicy,
    GoldCollateralLoan,
    GoldHoldingCostBasis,
    GoldTradeRecord,
    PhysicalDeliveryRequest,
    PurityTierConfig,
)
from app.models.gold import GoldAccount
from app.services.audit_service import log_activity
from app.services.gold_service import get_active_rate, record_gold_transaction
from app.utils.formatters import next_code


DEFAULT_TIERS = [
    ("24K", Decimal("150.00"), Decimal("1.00")),
    ("22K", Decimal("250.00"), Decimal("3.50")),
    ("18K", Decimal("320.00"), Decimal("5.00")),
    ("Silver", Decimal("0.00"), Decimal("0.00")),
]


def ensure_defaults(db: Session) -> CompanyGoldPolicy:
    policy = db.query(CompanyGoldPolicy).filter(CompanyGoldPolicy.policy_code == "DEFAULT").first()
    if not policy:
        policy = CompanyGoldPolicy(policy_code="DEFAULT")
        db.add(policy)
        db.flush()

    for purity, mk, wst in DEFAULT_TIERS:
        exists = db.query(PurityTierConfig).filter(PurityTierConfig.purity == purity).first()
        if not exists:
            db.add(PurityTierConfig(purity=purity, making_charge_per_gram=mk, wastage_percentage=wst, is_active=True))
    db.flush()
    return policy


def _get_or_init_cost_basis(db: Session, account: GoldAccount) -> GoldHoldingCostBasis:
    cb = db.query(GoldHoldingCostBasis).filter(GoldHoldingCostBasis.gold_account_id == account.id).first()
    if not cb:
        rate = get_active_rate(db, account.gold_purity)
        r_val = Decimal(str(rate.rate_per_gram)) if rate else Decimal("0.00")
        bal = Decimal(str(account.current_balance)).quantize(Decimal("0.0001"))
        cb = GoldHoldingCostBasis(
            gold_account_id=account.id,
            total_grams_tracked=bal,
            avg_buy_rate_per_gram=r_val,
            total_cost_basis=(bal * r_val).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        )
        db.add(cb)
        db.flush()
    return cb


def buy_gold_with_tiers(
    db: Session,
    *,
    account: GoldAccount,
    grams: Decimal,
    user: User,
) -> GoldTradeRecord:
    ensure_defaults(db)
    grams_q = Decimal(str(grams)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    rate_obj = get_active_rate(db, account.gold_purity)
    if not rate_obj:
        raise BadRequestException(f"No active demo rate for {account.gold_purity}")
    rate_val = Decimal(str(rate_obj.rate_per_gram)).quantize(Decimal("0.01"))

    tier = db.query(PurityTierConfig).filter(PurityTierConfig.purity == account.gold_purity).first()
    mk_per_g = Decimal(str(tier.making_charge_per_gram)) if tier else Decimal("0.00")
    wst_pct = Decimal(str(tier.wastage_percentage)) if tier else Decimal("0.00")

    base_amt = (grams_q * rate_val).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    making_charges = (grams_q * mk_per_g).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    wastage_charges = (base_amt * (wst_pct / Decimal("100"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    total_amount = (base_amt + making_charges + wastage_charges).quantize(Decimal("0.01"))

    cb = _get_or_init_cost_basis(db, account)
    new_total_grams = (Decimal(str(cb.total_grams_tracked)) + grams_q).quantize(Decimal("0.0001"))
    new_total_cost = (Decimal(str(cb.total_cost_basis)) + base_amt).quantize(Decimal("0.01"))
    cb.total_grams_tracked = new_total_grams
    cb.total_cost_basis = new_total_cost
    if new_total_grams > Decimal("0"):
        cb.avg_buy_rate_per_gram = (new_total_cost / new_total_grams).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    record_gold_transaction(
        db,
        account=account,
        transaction_type="Purchase",
        grams=grams_q,
        rate_per_gram=rate_val,
        amount=total_amount,
        description=f"Digital Gold Buy ({account.gold_purity}) incl. making & wastage",
        user=user,
    )

    max_id = db.query(func.max(GoldTradeRecord.id)).scalar()
    trade = GoldTradeRecord(
        trade_code=next_code("TRD", max_id, 6),
        gold_account_id=account.id,
        customer_id=account.customer_id,
        trade_type="BUY",
        purity=account.gold_purity,
        grams=grams_q,
        rate_per_gram=rate_val,
        making_charges=making_charges,
        wastage_charges=wastage_charges,
        total_amount=total_amount,
        cost_basis_rate=cb.avg_buy_rate_per_gram,
        realized_profit=Decimal("0.00"),
        created_by_user_id=user.id,
    )
    db.add(trade)
    db.flush()
    return trade


def sell_gold_with_profit(
    db: Session,
    *,
    account: GoldAccount,
    grams: Optional[Decimal],
    sell_all: bool,
    user: User,
) -> GoldTradeRecord:
    avail = Decimal(str(account.current_balance)).quantize(Decimal("0.0001"))
    if avail <= Decimal("0"):
        raise BadRequestException("No gold holdings available to sell")

    sell_grams = avail if sell_all else Decimal(str(grams or 0)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    if sell_grams <= Decimal("0"):
        raise BadRequestException("Sell grams must be greater than zero")
    if sell_grams > avail:
        raise BadRequestException(f"Cannot sell {sell_grams} g; available balance is {avail} g")

    rate_obj = get_active_rate(db, account.gold_purity)
    if not rate_obj:
        raise BadRequestException(f"No active demo rate for {account.gold_purity}")
    sell_rate = Decimal(str(rate_obj.rate_per_gram)).quantize(Decimal("0.01"))

    cb = _get_or_init_cost_basis(db, account)
    avg_buy = Decimal(str(cb.avg_buy_rate_per_gram)).quantize(Decimal("0.01"))
    proceeds = (sell_grams * sell_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    realized_profit = ((sell_rate - avg_buy) * sell_grams).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    remaining_grams = max(Decimal("0.0000"), (Decimal(str(cb.total_grams_tracked)) - sell_grams).quantize(Decimal("0.0001")))
    cb.total_grams_tracked = remaining_grams
    cb.total_cost_basis = (remaining_grams * avg_buy).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    record_gold_transaction(
        db,
        account=account,
        transaction_type="Debit",
        grams=sell_grams,
        rate_per_gram=sell_rate,
        amount=proceeds,
        description=f"Digital Gold Sell ({account.gold_purity}) | Profit: INR {realized_profit}",
        user=user,
    )

    max_id = db.query(func.max(GoldTradeRecord.id)).scalar()
    trade = GoldTradeRecord(
        trade_code=next_code("TRD", max_id, 6),
        gold_account_id=account.id,
        customer_id=account.customer_id,
        trade_type="SELL",
        purity=account.gold_purity,
        grams=sell_grams,
        rate_per_gram=sell_rate,
        making_charges=Decimal("0.00"),
        wastage_charges=Decimal("0.00"),
        total_amount=proceeds,
        cost_basis_rate=avg_buy,
        realized_profit=realized_profit,
        created_by_user_id=user.id,
    )
    db.add(trade)
    db.flush()
    return trade


def request_physical_delivery(
    db: Session,
    *,
    account: GoldAccount,
    grams: Decimal,
    delivery_address: str,
    user: User,
) -> PhysicalDeliveryRequest:
    policy = ensure_defaults(db)
    if not policy.allow_physical_delivery:
        raise ForbiddenException("Physical gold delivery is currently disabled by company policy")

    grams_q = Decimal(str(grams)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    service_charge = (
        Decimal(str(policy.delivery_base_charge)) + grams_q * Decimal(str(policy.delivery_charge_per_gram))
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    rate_obj = get_active_rate(db, account.gold_purity)
    rate_val = Decimal(str(rate_obj.rate_per_gram)) if rate_obj else Decimal("0.00")

    record_gold_transaction(
        db,
        account=account,
        transaction_type="Redemption",
        grams=grams_q,
        rate_per_gram=rate_val,
        description=f"Physical Gold Delivery ({grams_q} g) | Service Charge: INR {service_charge}",
        user=user,
    )

    max_id = db.query(func.max(PhysicalDeliveryRequest.id)).scalar()
    req = PhysicalDeliveryRequest(
        delivery_code=next_code("DLV", max_id, 5),
        gold_account_id=account.id,
        customer_id=account.customer_id,
        grams=grams_q,
        service_charge=service_charge,
        delivery_address=delivery_address.strip(),
        status="Requested",
        created_by_user_id=user.id,
    )
    db.add(req)
    log_activity(
        db,
        user=user,
        action="Physical Delivery Request",
        module="Digital Gold",
        record_id=req.delivery_code,
        description=f"Requested {grams_q} g physical delivery (service charge INR {service_charge})",
    )
    db.flush()
    return req


def request_collateral_loan(
    db: Session,
    *,
    account: GoldAccount,
    collateral_grams: Decimal,
    requested_amount_inr: Optional[Decimal],
    tenure_months: int,
    user: User,
) -> GoldCollateralLoan:
    policy = ensure_defaults(db)
    if not policy.allow_gold_collateral_loans:
        raise ForbiddenException("Gold-collateral loans are currently disabled by company policy")

    grams_q = Decimal(str(collateral_grams)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    avail = Decimal(str(account.current_balance)).quantize(Decimal("0.0001"))
    if grams_q > avail:
        raise BadRequestException(f"Insufficient gold balance ({avail} g) for collateral of {grams_q} g")

    rate_obj = get_active_rate(db, account.gold_purity)
    if not rate_obj:
        raise BadRequestException(f"No active demo rate for {account.gold_purity}")
    rate_val = Decimal(str(rate_obj.rate_per_gram)).quantize(Decimal("0.01"))

    collateral_value = (grams_q * rate_val).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    max_loan = (collateral_value * (Decimal(str(policy.max_ltv_percentage)) / Decimal("100"))).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    loan_amt = Decimal(str(requested_amount_inr)).quantize(Decimal("0.01")) if requested_amount_inr else max_loan
    if loan_amt > max_loan:
        raise BadRequestException(f"Requested loan INR {loan_amt} exceeds max LTV ({policy.max_ltv_percentage}%) limit of INR {max_loan}")

    max_id = db.query(func.max(GoldCollateralLoan.id)).scalar()
    loan = GoldCollateralLoan(
        loan_code=next_code("LOAN", max_id, 5),
        gold_account_id=account.id,
        customer_id=account.customer_id,
        collateral_grams=grams_q,
        collateral_value_inr=collateral_value,
        loan_amount_inr=loan_amt,
        ltv_percentage=((loan_amt / collateral_value) * Decimal("100")).quantize(Decimal("0.01")),
        interest_rate_annual=policy.annual_interest_rate,
        tenure_months=tenure_months,
        status="Active",
        created_by_user_id=user.id,
    )
    db.add(loan)
    log_activity(
        db,
        user=user,
        action="Gold Collateral Loan",
        module="Digital Gold",
        record_id=loan.loan_code,
        description=f"Sanctioned demo collateral loan {loan.loan_code} for INR {loan_amt} against {grams_q} g",
    )
    db.flush()
    return loan
