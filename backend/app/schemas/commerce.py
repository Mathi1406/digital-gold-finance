from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, Field


class ProductCreate(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    product_code: Optional[str] = None
    category: str
    metal_type: str = "Gold"
    purity: str
    gross_weight: Decimal = Field(gt=Decimal("0"))
    net_weight: Decimal = Field(gt=Decimal("0"))
    stone_weight: Decimal = Field(default=Decimal("0.0000"), ge=Decimal("0"))
    making_charges: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    wastage_percentage: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    image_url: Optional[str] = None
    description: Optional[str] = None
    availability_status: str = "In Stock"


class ProductUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=180)
    category: Optional[str] = None
    metal_type: Optional[str] = None
    purity: Optional[str] = None
    gross_weight: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    net_weight: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    stone_weight: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    making_charges: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    wastage_percentage: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    image_url: Optional[str] = None
    description: Optional[str] = None
    availability_status: Optional[str] = None


class ProductOut(BaseModel):
    id: int
    product_code: str
    name: str
    category: str
    metal_type: str
    purity: str
    gross_weight: Decimal
    net_weight: Decimal
    stone_weight: Decimal
    making_charges: Decimal
    wastage_percentage: Decimal
    image_url: Optional[str] = None
    description: Optional[str] = None
    availability_status: str
    estimated_price: Decimal = Decimal("0.00")
    created_at: datetime

    model_config = {"from_attributes": True}


class OrderItemCreate(BaseModel):
    product_id: Optional[int] = None
    item_name: Optional[str] = None
    quantity: int = Field(default=1, ge=1)
    weight_grams: Optional[Decimal] = Field(default=None, gt=Decimal("0"))


class OrderCreate(BaseModel):
    customer_id: int
    gold_account_id: Optional[int] = None
    order_type: str = Field(
        pattern="^(Digital Gold Purchase|Gold Redemption|Jewellery Purchase|Gold Exchange)$"
    )
    gold_purity: str = "22K"
    gold_weight: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    purchase_amount: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    discount_amount: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    is_draft: bool = False
    notes: Optional[str] = None
    items: List[OrderItemCreate] = []


class OrderUpdate(BaseModel):
    gold_weight: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    discount_amount: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    notes: Optional[str] = None
    order_status: Optional[str] = None


class OrderReverseRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=500)


class OrderItemOut(BaseModel):
    id: int
    product_id: Optional[int] = None
    item_name: str
    quantity: int
    weight_grams: Decimal
    rate_per_gram: Decimal
    making_charges: Decimal
    wastage_charges: Decimal
    line_total: Decimal

    model_config = {"from_attributes": True}


class OrderOut(BaseModel):
    id: int
    order_code: str
    customer_id: int
    customer_name: Optional[str] = None
    customer_code: Optional[str] = None
    gold_account_id: Optional[int] = None
    order_date: datetime
    order_type: str
    gold_weight: Decimal
    gold_purity: str
    gold_rate: Decimal
    product_amount: Decimal
    making_charges: Decimal
    wastage_charges: Decimal
    gst_amount: Decimal
    discount_amount: Decimal
    total_amount: Decimal
    payment_status: str
    order_status: str
    notes: Optional[str] = None
    reversal_reason: Optional[str] = None
    items: List[OrderItemOut] = []
    created_at: datetime

    model_config = {"from_attributes": True}


class PaymentCreate(BaseModel):
    customer_id: int
    order_id: Optional[int] = None
    gold_account_id: Optional[int] = None
    scheme_enrolment_id: Optional[int] = None
    payment_amount: Decimal = Field(gt=Decimal("0"))
    payment_method: str = Field(
        pattern="^(Cash|UPI \\(simulated\\)|Bank Transfer \\(simulated\\)|Card \\(simulated\\)|Other)$"
    )
    transaction_reference: Optional[str] = None
    idempotency_key: Optional[str] = None
    notes: Optional[str] = None
    auto_simulate_success: bool = False


class PaymentSimulateRequest(BaseModel):
    transaction_reference: Optional[str] = None
    notes: Optional[str] = None


class PaymentOut(BaseModel):
    id: int
    payment_code: str
    receipt_number: str
    idempotency_key: Optional[str] = None
    customer_id: int
    customer_name: Optional[str] = None
    order_id: Optional[int] = None
    order_code: Optional[str] = None
    gold_account_id: Optional[int] = None
    scheme_enrolment_id: Optional[int] = None
    payment_date: datetime
    payment_amount: Decimal
    payment_method: str
    transaction_reference: Optional[str] = None
    payment_status: str
    collected_by_name: Optional[str] = None
    is_reconciled: bool
    reconciled_at: Optional[datetime] = None
    notes: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}
