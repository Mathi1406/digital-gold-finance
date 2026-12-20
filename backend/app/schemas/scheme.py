from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field


class SchemeCreate(BaseModel):
    scheme_name: str = Field(min_length=2, max_length=150)
    scheme_type: str = Field(
        pattern="^(Digital Gold Savings|Monthly Gold Savings|Fixed Amount Savings|Flexible Savings|One-Time Gold Savings)$"
    )
    minimum_amount: Decimal = Field(gt=Decimal("0"))
    maximum_amount: Decimal = Field(gt=Decimal("0"))
    duration_months: int = Field(ge=1, le=120)
    instalment_frequency: str = "Monthly"
    number_of_instalments: int = Field(ge=1, le=120)
    eligibility: Optional[str] = None
    benefit_percentage: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    benefit_description: Optional[str] = None
    gold_purity: str = Field(default="22K", pattern="^(18K|22K|24K)$")
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: str = "Active"


class SchemeUpdate(BaseModel):
    scheme_name: Optional[str] = None
    minimum_amount: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    maximum_amount: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    duration_months: Optional[int] = Field(default=None, ge=1)
    number_of_instalments: Optional[int] = Field(default=None, ge=1)
    eligibility: Optional[str] = None
    benefit_percentage: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    benefit_description: Optional[str] = None
    status: Optional[str] = None


class SchemeOut(BaseModel):
    id: int
    scheme_code: str
    scheme_name: str
    scheme_type: str
    minimum_amount: Decimal
    maximum_amount: Decimal
    duration_months: int
    instalment_frequency: str
    number_of_instalments: int
    eligibility: Optional[str] = None
    benefit_percentage: Decimal
    benefit_description: Optional[str] = None
    gold_purity: str
    start_date: date
    end_date: Optional[date] = None
    status: str
    enrolments_count: int = 0
    created_at: datetime

    model_config = {"from_attributes": True}


class SchemeEnrolmentCreate(BaseModel):
    customer_id: int
    instalment_amount: Decimal = Field(gt=Decimal("0"))
    enrolment_date: Optional[date] = None
    pay_initial_instalment: bool = False
    payment_method: str = "UPI (simulated)"


class SchemeEnrolmentOut(BaseModel):
    id: int
    scheme_account_code: str
    customer_id: int
    customer_name: Optional[str] = None
    customer_code: Optional[str] = None
    scheme_id: int
    scheme_name: Optional[str] = None
    scheme_type: Optional[str] = None
    gold_purity: Optional[str] = None
    benefit_percentage: Decimal = Decimal("0.00")
    enrolment_date: date
    maturity_date: date
    instalment_amount: Decimal
    total_paid: Decimal
    gold_accumulated: Decimal
    paid_instalments: int
    outstanding_instalments: int
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class SchemeInstalmentCreate(BaseModel):
    amount: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    payment_method: str = "UPI (simulated)"
    simulate_success: bool = True


class SchemeInstalmentOut(BaseModel):
    id: int
    instalment_code: str
    enrolment_id: int
    instalment_number: int
    due_date: date
    paid_date: Optional[date] = None
    amount: Decimal
    gold_rate: Decimal
    gold_credited: Decimal
    payment_id: Optional[int] = None
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}
