from datetime import date
from typing import List, Optional
from sqlalchemy import Date, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import SoftDeleteMixin, TimestampMixin


class Customer(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    customer_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), unique=True, nullable=True, index=True)
    assigned_staff_id: Mapped[Optional[int]] = mapped_column(ForeignKey("staff.id"), nullable=True, index=True)
    branch_id: Mapped[Optional[int]] = mapped_column(ForeignKey("branches.id"), nullable=True, index=True)

    full_name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    mobile_number: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    date_of_birth: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    gender: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    state: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    pincode: Mapped[Optional[str]] = mapped_column(String(15), nullable=True)
    registration_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    customer_type: Mapped[str] = mapped_column(String(40), default="Retail", nullable=False)
    customer_status: Mapped[str] = mapped_column(String(30), default="Active", nullable=False, index=True)

    # Demo KYC fields only (no real Aadhaar/PAN stored)
    kyc_status: Mapped[str] = mapped_column(String(30), default="Pending", nullable=False, index=True)
    verification_status: Mapped[str] = mapped_column(String(30), default="Unverified", nullable=False)
    verification_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    document_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    document_reference: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)

    user: Mapped[Optional["User"]] = relationship("User", back_populates="customer_profile")
    assigned_staff: Mapped[Optional["Staff"]] = relationship("Staff", back_populates="assigned_customers")
    gold_accounts: Mapped[List["GoldAccount"]] = relationship("GoldAccount", back_populates="customer")
    orders: Mapped[List["Order"]] = relationship("Order", back_populates="customer")
    payments: Mapped[List["Payment"]] = relationship("Payment", back_populates="customer")
    scheme_enrolments: Mapped[List["SchemeEnrolment"]] = relationship("SchemeEnrolment", back_populates="customer")
