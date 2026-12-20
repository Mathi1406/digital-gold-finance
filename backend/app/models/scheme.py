from datetime import date
from decimal import Decimal
from typing import List, Optional
from sqlalchemy import Date, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin


class Scheme(Base, TimestampMixin):
    __tablename__ = "schemes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    scheme_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    scheme_name: Mapped[str] = mapped_column(String(150), nullable=False)
    scheme_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    # Digital Gold Savings, Monthly Gold Savings, Fixed Amount Savings, Flexible Savings, One-Time Gold Savings
    minimum_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    maximum_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    duration_months: Mapped[int] = mapped_column(Integer, nullable=False)
    instalment_frequency: Mapped[str] = mapped_column(String(30), default="Monthly", nullable=False)
    number_of_instalments: Mapped[int] = mapped_column(Integer, nullable=False)
    eligibility: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    benefit_percentage: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0.00"), nullable=False)
    benefit_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    gold_purity: Mapped[str] = mapped_column(String(10), default="22K", nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Active", nullable=False, index=True)

    enrolments: Mapped[List["SchemeEnrolment"]] = relationship("SchemeEnrolment", back_populates="scheme")


class SchemeEnrolment(Base, TimestampMixin):
    __tablename__ = "scheme_enrolments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    scheme_account_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False, index=True)
    scheme_id: Mapped[int] = mapped_column(ForeignKey("schemes.id"), nullable=False, index=True)
    enrolment_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    maturity_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    instalment_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    total_paid: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    gold_accumulated: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0.0000"), nullable=False)
    paid_instalments: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    outstanding_instalments: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="Active", nullable=False, index=True)
    # Active, Completed, Matured, Cancelled, Suspended

    customer: Mapped["Customer"] = relationship("Customer", back_populates="scheme_enrolments")
    scheme: Mapped["Scheme"] = relationship("Scheme", back_populates="enrolments")
    instalments: Mapped[List["SchemeInstalment"]] = relationship(
        "SchemeInstalment", back_populates="enrolment", order_by="SchemeInstalment.instalment_number"
    )


class SchemeInstalment(Base, TimestampMixin):
    __tablename__ = "scheme_instalments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    instalment_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    enrolment_id: Mapped[int] = mapped_column(ForeignKey("scheme_enrolments.id"), nullable=False, index=True)
    instalment_number: Mapped[int] = mapped_column(Integer, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    paid_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    gold_rate: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    gold_credited: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0.0000"), nullable=False)
    payment_id: Mapped[Optional[int]] = mapped_column(ForeignKey("payments.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Paid", nullable=False, index=True)

    enrolment: Mapped["SchemeEnrolment"] = relationship("SchemeEnrolment", back_populates="instalments")
