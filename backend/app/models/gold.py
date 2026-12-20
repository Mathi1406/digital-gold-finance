from datetime import date, datetime, time
from decimal import Decimal
from typing import List, Optional
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, Time
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, utcnow


class GoldAccount(Base, TimestampMixin):
    __tablename__ = "gold_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    account_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    account_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False, index=True)
    account_type: Mapped[str] = mapped_column(String(30), nullable=False)  # 18K Gold, 22K Gold, 24K Gold
    gold_purity: Mapped[str] = mapped_column(String(10), nullable=False, index=True)  # 18K, 22K, 24K
    opening_date: Mapped[date] = mapped_column(Date, nullable=False)
    opening_balance: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0.0000"), nullable=False)
    current_balance: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0.0000"), nullable=False)
    total_purchased_gold: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0.0000"), nullable=False)
    total_redeemed_gold: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0.0000"), nullable=False)
    account_status: Mapped[str] = mapped_column(String(20), default="Active", nullable=False, index=True)

    customer: Mapped["Customer"] = relationship("Customer", back_populates="gold_accounts")
    transactions: Mapped[List["GoldTransaction"]] = relationship(
        "GoldTransaction", back_populates="gold_account", order_by="desc(GoldTransaction.id)"
    )


class GoldTransaction(Base, TimestampMixin):
    """Immutable gold transaction ledger. Never update/delete; use Reversal/Adjustment entries."""
    __tablename__ = "gold_transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    transaction_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    gold_account_id: Mapped[int] = mapped_column(ForeignKey("gold_accounts.id"), nullable=False, index=True)
    transaction_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    # Purchase, Credit, Debit, Redemption, Transfer In, Transfer Out, Reversal, Adjustment, Scheme Credit
    grams: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    rate_per_gram: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    balance_before: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    balance_after: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    reference_transaction_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("gold_transactions.id"), nullable=True
    )
    order_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    transaction_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)

    gold_account: Mapped["GoldAccount"] = relationship("GoldAccount", back_populates="transactions")


class GoldRate(Base, TimestampMixin):
    __tablename__ = "gold_rates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    rate_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    metal_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # Gold, Silver
    purity: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # 18K, 22K, 24K, Silver
    rate_per_gram: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    effective_time: Mapped[time] = mapped_column(Time, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="Active", nullable=False, index=True)
    # Active, Inactive, Scheduled
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
