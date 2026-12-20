from datetime import date, datetime, time
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field


class GoldAccountCreate(BaseModel):
    customer_id: int
    gold_purity: str = Field(pattern="^(18K|22K|24K)$")
    opening_balance: Decimal = Field(default=Decimal("0.0000"), ge=Decimal("0"))
    opening_date: Optional[date] = None


class GoldAccountOut(BaseModel):
    id: int
    account_code: str
    account_number: str
    customer_id: int
    customer_name: Optional[str] = None
    customer_code: Optional[str] = None
    account_type: str
    gold_purity: str
    opening_date: date
    opening_balance: Decimal
    current_balance: Decimal
    total_purchased_gold: Decimal
    total_redeemed_gold: Decimal
    account_status: str
    current_rate: Decimal = Decimal("0.00")
    estimated_value: Decimal = Decimal("0.00")
    total_transactions: int = 0
    created_at: datetime

    model_config = {"from_attributes": True}


class GoldTransactionCreate(BaseModel):
    transaction_type: str = Field(
        pattern="^(Purchase|Credit|Debit|Redemption|Adjustment|Reversal)$"
    )
    grams: Decimal = Field(gt=Decimal("0"))
    rate_per_gram: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    description: Optional[str] = None
    reference_transaction_id: Optional[int] = None


class GoldTransferCreate(BaseModel):
    from_account_id: int
    to_account_id: int
    grams: Decimal = Field(gt=Decimal("0"))
    description: Optional[str] = None


class GoldTransactionOut(BaseModel):
    id: int
    transaction_code: str
    gold_account_id: int
    account_number: Optional[str] = None
    customer_name: Optional[str] = None
    transaction_type: str
    grams: Decimal
    rate_per_gram: Decimal
    amount: Decimal
    balance_before: Decimal
    balance_after: Decimal
    reference_transaction_id: Optional[int] = None
    order_id: Optional[int] = None
    description: Optional[str] = None
    transaction_date: datetime
    created_at: datetime

    model_config = {"from_attributes": True}


class GoldRateCreate(BaseModel):
    metal_type: str = Field(default="Gold", pattern="^(Gold|Silver)$")
    purity: str = Field(pattern="^(18K|22K|24K|Silver)$")
    rate_per_gram: Decimal = Field(gt=Decimal("0"))
    effective_date: Optional[date] = None
    effective_time: Optional[time] = None
    status: str = Field(default="Active", pattern="^(Active|Inactive|Scheduled)$")


class GoldRateUpdate(BaseModel):
    rate_per_gram: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    effective_date: Optional[date] = None
    effective_time: Optional[time] = None
    status: Optional[str] = Field(default=None, pattern="^(Active|Inactive|Scheduled)$")


class GoldRateOut(BaseModel):
    id: int
    rate_code: str
    metal_type: str
    purity: str
    rate_per_gram: Decimal
    effective_date: date
    effective_time: time
    status: str
    is_demo: bool
    created_by_name: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}
