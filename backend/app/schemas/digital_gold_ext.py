from datetime import datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field


class PolicyOut(BaseModel):
    allow_physical_delivery: bool
    delivery_base_charge: Decimal
    delivery_charge_per_gram: Decimal
    allow_gold_collateral_loans: bool
    max_ltv_percentage: Decimal
    annual_interest_rate: Decimal

    model_config = {"from_attributes": True}


class PolicyUpdate(BaseModel):
    allow_physical_delivery: Optional[bool] = None
    delivery_base_charge: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    delivery_charge_per_gram: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    allow_gold_collateral_loans: Optional[bool] = None
    max_ltv_percentage: Optional[Decimal] = Field(default=None, gt=Decimal("0"), le=Decimal("90"))
    annual_interest_rate: Optional[Decimal] = Field(default=None, gt=Decimal("0"))


class PurityTierOut(BaseModel):
    id: int
    purity: str
    making_charge_per_gram: Decimal
    wastage_percentage: Decimal
    active_rate_per_gram: Decimal = Decimal("0.00")
    is_active: bool

    model_config = {"from_attributes": True}


class PurityTierUpdate(BaseModel):
    making_charge_per_gram: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    wastage_percentage: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    is_active: Optional[bool] = None


class BuyGoldRequest(BaseModel):
    gold_account_id: int
    grams: Decimal = Field(gt=Decimal("0"))


class SellGoldRequest(BaseModel):
    gold_account_id: int
    grams: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    sell_all: bool = False


class TradeOut(BaseModel):
    id: int
    trade_code: str
    gold_account_id: int
    customer_id: int
    trade_type: str
    purity: str
    grams: Decimal
    rate_per_gram: Decimal
    making_charges: Decimal
    wastage_charges: Decimal
    total_amount: Decimal
    cost_basis_rate: Decimal
    realized_profit: Decimal
    trade_date: datetime

    model_config = {"from_attributes": True}


class PhysicalDeliveryCreate(BaseModel):
    gold_account_id: int
    grams: Decimal = Field(gt=Decimal("0"))
    delivery_address: str = Field(min_length=5, max_length=500)


class PhysicalDeliveryOut(BaseModel):
    id: int
    delivery_code: str
    gold_account_id: int
    customer_id: int
    grams: Decimal
    service_charge: Decimal
    delivery_address: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class CollateralLoanCreate(BaseModel):
    gold_account_id: int
    collateral_grams: Decimal = Field(gt=Decimal("0"))
    requested_amount_inr: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    tenure_months: int = Field(default=12, ge=1, le=60)


class CollateralLoanOut(BaseModel):
    id: int
    loan_code: str
    gold_account_id: int
    customer_id: int
    collateral_grams: Decimal
    collateral_value_inr: Decimal
    loan_amount_inr: Decimal
    ltv_percentage: Decimal
    interest_rate_annual: Decimal
    tenure_months: int
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}
