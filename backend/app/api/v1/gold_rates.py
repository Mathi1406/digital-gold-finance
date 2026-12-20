from datetime import date, datetime, time
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import NotFoundException
from app.models.auth import User
from app.models.gold import GoldRate
from app.permissions.rbac import require_permission
from app.schemas.gold import GoldRateCreate, GoldRateOut, GoldRateUpdate
from app.services.audit_service import log_activity, log_audit
from app.services.gold_service import get_active_rate
from app.utils.formatters import next_code

router = APIRouter(prefix="/gold-rates", tags=["Gold Rates (DEMO)"])


def _serialize_rate(r: GoldRate, db: Session) -> GoldRateOut:
    creator_name = None
    if r.created_by_user_id:
        u = db.query(User).filter(User.id == r.created_by_user_id).first()
        creator_name = u.full_name if u else None
    return GoldRateOut(
        id=r.id,
        rate_code=r.rate_code,
        metal_type=r.metal_type,
        purity=r.purity,
        rate_per_gram=r.rate_per_gram,
        effective_date=r.effective_date,
        effective_time=r.effective_time,
        status=r.status,
        is_demo=r.is_demo,
        created_by_name=creator_name,
        created_at=r.created_at,
    )


@router.get("")
def list_gold_rates(
    purity: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(require_permission("gold_rates:read")),
    db: Session = Depends(get_db),
):
    query = db.query(GoldRate)
    if purity:
        query = query.filter(GoldRate.purity == purity)
    if status_filter:
        query = query.filter(GoldRate.status == status_filter)
    rates = query.order_by(GoldRate.effective_date.desc(), GoldRate.effective_time.desc(), GoldRate.id.desc()).limit(100).all()

    active_summary = {}
    for p in ("24K", "22K", "18K", "Silver"):
        r = get_active_rate(db, p)
        if r:
            active_summary[p] = float(r.rate_per_gram)

    return {
        "demo_notice": "DEMO RATE — Fictional test values only, not live market prices.",
        "active_rates": active_summary,
        "items": [_serialize_rate(r, db) for r in rates],
    }


@router.get("/history")
def get_gold_rate_history(
    purity: Optional[str] = Query(default=None),
    limit: int = Query(default=60, ge=1, le=300),
    current_user: User = Depends(require_permission("gold_rates:read")),
    db: Session = Depends(get_db),
):
    query = db.query(GoldRate)
    if purity:
        query = query.filter(GoldRate.purity == purity)
    rates = query.order_by(GoldRate.effective_date.asc(), GoldRate.effective_time.asc(), GoldRate.id.asc()).limit(limit).all()
    return {
        "demo_notice": "DEMO RATE — Fictional historical rate trend.",
        "items": [_serialize_rate(r, db) for r in rates],
    }


@router.post("", response_model=GoldRateOut, status_code=201)
def create_gold_rate(
    payload: GoldRateCreate,
    current_user: User = Depends(require_permission("gold_rates:write")),
    db: Session = Depends(get_db),
):
    now = datetime.now()
    eff_date = payload.effective_date or date.today()
    eff_time = payload.effective_time or time(now.hour, now.minute, now.second)

    if payload.status == "Active":
        db.query(GoldRate).filter(
            GoldRate.purity == payload.purity,
            GoldRate.status == "Active",
        ).update({"status": "Inactive"})

    max_id = db.query(func.max(GoldRate.id)).scalar()
    rate = GoldRate(
        rate_code=next_code("RATE", max_id, 5),
        metal_type=payload.metal_type,
        purity=payload.purity,
        rate_per_gram=payload.rate_per_gram,
        effective_date=eff_date,
        effective_time=eff_time,
        status=payload.status,
        is_demo=True,
        created_by_user_id=current_user.id,
    )
    db.add(rate)
    db.flush()

    log_activity(
        db,
        user=current_user,
        action="Create Gold Rate",
        module="Gold Rates",
        record_id=rate.rate_code,
        description=f"Set DEMO {rate.purity} rate to INR {rate.rate_per_gram}/g ({rate.status})",
    )
    log_audit(
        db,
        user=current_user,
        action="CREATE_GOLD_RATE",
        entity_type="gold_rate",
        entity_id=rate.id,
        after_state={"purity": rate.purity, "rate": str(rate.rate_per_gram), "status": rate.status},
    )
    db.commit()
    db.refresh(rate)
    return _serialize_rate(rate, db)


@router.put("/{rate_id}", response_model=GoldRateOut)
def update_gold_rate(
    rate_id: int,
    payload: GoldRateUpdate,
    current_user: User = Depends(require_permission("gold_rates:write")),
    db: Session = Depends(get_db),
):
    rate = db.query(GoldRate).filter(GoldRate.id == rate_id).first()
    if not rate:
        raise NotFoundException("Gold Rate")

    if payload.status == "Active":
        db.query(GoldRate).filter(
            GoldRate.purity == rate.purity,
            GoldRate.status == "Active",
            GoldRate.id != rate.id,
        ).update({"status": "Inactive"})

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(rate, k, v)

    log_activity(
        db,
        user=current_user,
        action="Update Gold Rate",
        module="Gold Rates",
        record_id=rate.rate_code,
        description=f"Updated DEMO {rate.purity} rate ({rate.status})",
    )
    db.commit()
    db.refresh(rate)
    return _serialize_rate(rate, db)
