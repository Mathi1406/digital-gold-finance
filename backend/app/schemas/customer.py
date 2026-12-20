from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, EmailStr, Field


class CustomerBase(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    mobile_number: str = Field(min_length=8, max_length=20)
    email: EmailStr
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    pincode: Optional[str] = None
    customer_type: str = "Retail"
    customer_status: str = "Active"
    assigned_staff_id: Optional[int] = None
    branch_id: Optional[int] = None
    kyc_status: str = "Pending"
    verification_status: str = "Unverified"
    verification_date: Optional[date] = None
    document_type: Optional[str] = None
    document_reference: Optional[str] = None


class CustomerCreate(CustomerBase):
    registration_date: Optional[date] = None


class CustomerUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    mobile_number: Optional[str] = Field(default=None, min_length=8, max_length=20)
    email: Optional[EmailStr] = None
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    pincode: Optional[str] = None
    customer_type: Optional[str] = None
    customer_status: Optional[str] = None
    assigned_staff_id: Optional[int] = None
    branch_id: Optional[int] = None
    kyc_status: Optional[str] = None
    verification_status: Optional[str] = None
    verification_date: Optional[date] = None
    document_type: Optional[str] = None
    document_reference: Optional[str] = None


class CustomerOut(CustomerBase):
    id: int
    customer_code: str
    registration_date: date
    total_gold_balance: Decimal = Decimal("0.0000")
    active_accounts_count: int = 0
    assigned_staff_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
