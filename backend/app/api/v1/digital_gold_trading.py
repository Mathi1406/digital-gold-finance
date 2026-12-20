from decimal import Decimal
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import ForbiddenException, NotFoundException
from app.models.auth import User
from app.models.digital_gold_ext import (
    GoldCollateralLoan,
    GoldHoldingCostBasis,
    GoldTradeRecord,
    PhysicalDeliveryRequest,
    PurityTierConfig,
)
from app.models.gold import GoldAccount
from app.permissions.rbac import get_scoped_customer_id, require_permission
from app.schemas.digital_gold_ext import (
    BuyGoldRequest,
    CollateralLoanCreate,
    CollateralLoanOut,
    PhysicalDeliveryCreate,
    PhysicalDeliveryOut,
    PolicyOut,
    PolicyUpdate,
    PurityTierOut,
    PurityTierUpdate,
    SellGoldRequest,
    TradeOut,
)
from app.services.digital_gold_trading_service import (
    buy_gold_with_tiers,
    ensure_defaults,
    request_collateral_loan,
    request_physical_delivery,
    sell_gold_with_profit,
)
from app.services.gold_service import get_active_rate

router = APIRouter(prefix="/digital-gold", tags=["Digital Gold Trading & Policies"])


def _get_authorized_account(db: Session, account_id: int, user: User) -> GoldAccount:
    acc = db.query(GoldAccount).filter(GoldAccount.id == account_id).first()
    if not acc:
        raise NotFoundException("Gold Account")
    scoped_cid = get_scoped_customer_id(user)
    if scoped_cid is not None and acc.customer_id != scoped_cid:
        raise ForbiddenException("You can only trade on your own gold accounts")
    return acc


@router.get("/policy", response_model=PolicyOut)
def get_company_policy(
    current_user: User = Depends(require_permission("gold_accounts:read", "gold_accounts:read_own")),
    db: Session = Depends(get_db),
):
    policy = ensure_defaults(db)
    db.commit()
    return policy


@router.put("/policy", response_model=PolicyOut)
def update_company_policy(
    payload: PolicyUpdate,
    current_user: User = Depends(require_permission("gold_rates:write", "settings:manage")),
    db: Session = Depends(get_db),
):
    policy = ensure_defaults(db)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(policy, k, v)
    policy.updated_by_user_id = current_user.id
    db.commit()
    db.refresh(policy)
    return policy


@router.get("/tiers", response_model=list[PurityTierOut])
def list_purity_tiers(
    current_user: User = Depends(require_permission("gold_rates:read")),
    db: Session = Depends(get_db),
):
    ensure_defaults(db)
    db.commit()
    tiers = db.query(PurityTierConfig).order_by(PurityTierConfig.purity.desc()).all()
    out = []
    for t in tiers:
        rate = get_active_rate(db, t.purity)
        out.append(
            PurityTierOut(
                id=t.id,
                purity=t.purity,
                making_charge_per_gram=t.making_charge_per_gram,
                wastage_percentage=t.wastage_percentage,
                active_rate_per_gram=rate.rate_per_gram if rate else Decimal("0.00"),
                is_active=t.is_active,
            )
        )
    return out


@router.put("/tiers/{purity}", response_model=PurityTierOut)
def update_purity_tier(
    purity: str,
    payload: PurityTierUpdate,
    current_user: User = Depends(require_permission("gold_rates:write")),
    db: Session = Depends(get_db),
):
    ensure_defaults(db)
    tier = db.query(PurityTierConfig).filter(PurityTierConfig.purity == purity).first()
    if not tier:
        raise NotFoundException("Purity Tier")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(tier, k, v)
    db.commit()
    db.refresh(tier)
    rate = get_active_rate(db, tier.purity)
    return PurityTierOut(
        id=tier.id,
        purity=tier.purity,
        making_charge_per_gram=tier.making_charge_per_gram,
        wastage_percentage=tier.wastage_percentage,
        active_rate_per_gram=rate.rate_per_gram if rate else Decimal("0.00"),
        is_active=tier.is_active,
    )


@router.get("/holdings/{account_id}/summary")
def get_holding_profit_summary(
    account_id: int,
    current_user: User = Depends(require_permission("gold_accounts:read", "gold_accounts:read_own")),
    db: Session = Depends(get_db),
):
    acc = _get_authorized_account(db, account_id, current_user)
    rate = get_active_rate(db, acc.gold_purity)
    curr_rate = Decimal(str(rate.rate_per_gram)) if rate else Decimal("0.00")
    cb = db.query(GoldHoldingCostBasis).filter(GoldHoldingCostBasis.gold_account_id == acc.id).first()
    avg_buy = Decimal(str(cb.avg_buy_rate_per_gram)) if cb else curr_rate
    bal = Decimal(str(acc.current_balance))
    unrealized_profit = ((curr_rate - avg_buy) * bal).quantize(Decimal("0.01"))
    return {
        "gold_account_id": acc.id,
        "account_number": acc.account_number,
        "purity": acc.gold_purity,
        "current_balance_grams": float(bal),
        "avg_buy_rate_per_gram": float(avg_buy),
        "current_rate_per_gram": float(curr_rate),
        "current_market_value": float((bal * curr_rate).quantize(Decimal("0.01"))),
        "unrealized_profit_inr": float(unrealized_profit),
    }


@router.post("/buy", response_model=TradeOut, status_code=201)
def buy_digital_gold(
    payload: BuyGoldRequest,
    current_user: User = Depends(require_permission("gold_accounts:write", "orders:write_own")),
    db: Session = Depends(get_db),
):
    acc = _get_authorized_account(db, payload.gold_account_id, current_user)
    trade = buy_gold_with_tiers(db, account=acc, grams=payload.grams, user=current_user)
    db.commit()
    db.refresh(trade)
    return trade


@router.post("/sell", response_model=TradeOut, status_code=201)
def sell_digital_gold(
    payload: SellGoldRequest,
    current_user: User = Depends(require_permission("gold_accounts:write", "orders:write_own")),
    db: Session = Depends(get_db),
):
    acc = _get_authorized_account(db, payload.gold_account_id, current_user)
    trade = sell_gold_with_profit(
        db, account=acc, grams=payload.grams, sell_all=payload.sell_all, user=current_user
    )
    db.commit()
    db.refresh(trade)
    return trade


@router.get("/trades", response_model=list[TradeOut])
def list_trades(
    current_user: User = Depends(require_permission("gold_accounts:read", "gold_accounts:read_own")),
    db: Session = Depends(get_db),
):
    q = db.query(GoldTradeRecord)
    scoped_cid = get_scoped_customer_id(current_user)
    if scoped_cid is not None:
        q = q.filter(GoldTradeRecord.customer_id == scoped_cid)
    return q.order_by(GoldTradeRecord.id.desc()).limit(50).all()


@router.post("/delivery", response_model=PhysicalDeliveryOut, status_code=201)
def create_physical_delivery(
    payload: PhysicalDeliveryCreate,
    current_user: User = Depends(require_permission("gold_accounts:write", "orders:write_own")),
    db: Session = Depends(get_db),
):
    acc = _get_authorized_account(db, payload.gold_account_id, current_user)
    req = request_physical_delivery(
        db, account=acc, grams=payload.grams, delivery_address=payload.delivery_address, user=current_user
    )
    db.commit()
    db.refresh(req)
    return req


@router.get("/delivery", response_model=list[PhysicalDeliveryOut])
def list_physical_deliveries(
    current_user: User = Depends(require_permission("gold_accounts:read", "gold_accounts:read_own")),
    db: Session = Depends(get_db),
):
    q = db.query(PhysicalDeliveryRequest)
    scoped_cid = get_scoped_customer_id(current_user)
    if scoped_cid is not None:
        q = q.filter(PhysicalDeliveryRequest.customer_id == scoped_cid)
    return q.order_by(PhysicalDeliveryRequest.id.desc()).limit(50).all()


@router.post("/loans", response_model=CollateralLoanOut, status_code=201)
def create_collateral_loan(
    payload: CollateralLoanCreate,
    current_user: User = Depends(require_permission("gold_accounts:write", "orders:write_own")),
    db: Session = Depends(get_db),
):
    acc = _get_authorized_account(db, payload.gold_account_id, current_user)
    loan = request_collateral_loan(
        db,
        account=acc,
        collateral_grams=payload.collateral_grams,
        requested_amount_inr=payload.requested_amount_inr,
        tenure_months=payload.tenure_months,
        user=current_user,
    )
    db.commit()
    db.refresh(loan)
    return loan


@router.get("/loans", response_model=list[CollateralLoanOut])
def list_collateral_loans(
    current_user: User = Depends(require_permission("gold_accounts:read", "gold_accounts:read_own")),
    db: Session = Depends(get_db),
):
    q = db.query(GoldCollateralLoan)
    scoped_cid = get_scoped_customer_id(current_user)
    if scoped_cid is not None:
        q = q.filter(GoldCollateralLoan.customer_id == scoped_cid)
    return q.order_by(GoldCollateralLoan.id.desc()).limit(50).all()
