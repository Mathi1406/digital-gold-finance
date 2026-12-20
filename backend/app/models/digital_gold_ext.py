from datetime import datetime
from decimal import Decimal
from typing import Optional
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, utcnow


class CompanyGoldPolicy(Base, TimestampMixin):
    """Configurable company policy flags for physical delivery and gold-collateral loans."""
    __tablename__ = "company_gold_policies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    policy_code: Mapped[str] = mapped_column(String(30), unique=True, default="DEFAULT", nullable=False)
    allow_physical_delivery: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    delivery_base_charge: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("250.00"), nullable=False)
    delivery_charge_per_gram: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("50.00"), nullable=False)
    allow_gold_collateral_loans: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    max_ltv_percentage: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("75.00"), nullable=False)
    annual_interest_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("10.50"), nullable=False)
    updated_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)


class PurityTierConfig(Base, TimestampMixin):
    """Metal purity tiers (24K, 22K, 18K and Silver), separate from product weights and charges."""
    __tablename__ = "purity_tier_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    purity: Mapped[str] = mapped_column(String(10), unique=True, nullable=False, index=True)  # 24K, 22K, 18K, Silver
    making_charge_per_gram: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    wastage_percentage: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0.00"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class GoldHoldingCostBasis(Base, TimestampMixin):
    """Tracks weighted-average buy price per gold account for profit calculation on sell."""
    __tablename__ = "gold_holding_cost_basis"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    gold_account_id: Mapped[int] = mapped_column(ForeignKey("gold_accounts.id"), unique=True, nullable=False, index=True)
    total_grams_tracked: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0.0000"), nullable=False)
    avg_buy_rate_per_gram: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    total_cost_basis: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)


class GoldTradeRecord(Base, TimestampMixin):
    """Records Buy/Sell digital gold trades with realized profit calculation."""
    __tablename__ = "gold_trade_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    trade_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    gold_account_id: Mapped[int] = mapped_column(ForeignKey("gold_accounts.id"), nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False, index=True)
    trade_type: Mapped[str] = mapped_column(String(10), nullable=False, index=True)  # BUY, SELL
    purity: Mapped[str] = mapped_column(String(10), nullable=False)
    grams: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    rate_per_gram: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    making_charges: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    wastage_charges: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    cost_basis_rate: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    realized_profit: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    trade_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)


class PhysicalDeliveryRequest(Base, TimestampMixin):
    """Optional physical gold delivery requests with service charges."""
    __tablename__ = "physical_delivery_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    delivery_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    gold_account_id: Mapped[int] = mapped_column(ForeignKey("gold_accounts.id"), nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False, index=True)
    grams: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    service_charge: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    delivery_address: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="Requested", nullable=False)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)


class GoldCollateralLoan(Base, TimestampMixin):
    """Optional gold-collateral loan requests against customer's digital gold holdings."""
    __tablename__ = "gold_collateral_loans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    loan_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    gold_account_id: Mapped[int] = mapped_column(ForeignKey("gold_accounts.id"), nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False, index=True)
    collateral_grams: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    collateral_value_inr: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    loan_amount_inr: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    ltv_percentage: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    interest_rate_annual: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    tenure_months: Mapped[int] = mapped_column(Integer, default=12, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="Active", nullable=False)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
