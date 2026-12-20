from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field


class BranchOut(BaseModel):
    id: int
    branch_code: str
    name: str
    city: str
    state: str
    address: Optional[str] = None
    phone: Optional[str] = None
    is_active: bool

    model_config = {"from_attributes": True}


class StaffCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    mobile_number: str = Field(min_length=8, max_length=20)
    role_name: str
    department: str
    branch_id: Optional[int] = None
    joining_date: Optional[date] = None
    status: str = "Active"
    password: Optional[str] = Field(default=None, min_length=6)


class StaffUpdate(BaseModel):
    full_name: Optional[str] = None
    mobile_number: Optional[str] = None
    role_name: Optional[str] = None
    department: Optional[str] = None
    branch_id: Optional[int] = None
    status: Optional[str] = None


class StaffOut(BaseModel):
    id: int
    staff_code: str
    user_id: int
    full_name: str
    email: str
    mobile_number: str
    role_name: str
    department: str
    branch_id: Optional[int] = None
    branch_name: Optional[str] = None
    joining_date: date
    status: str
    assigned_customers_count: int = 0
    created_at: datetime

    model_config = {"from_attributes": True}


class NotificationOut(BaseModel):
    id: int
    user_id: Optional[int] = None
    title: str
    message: str
    category: str
    severity: str
    is_read: bool
    link: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ActivityLogOut(BaseModel):
    id: int
    user_id: Optional[int] = None
    user_email: Optional[str] = None
    action: str
    module: str
    record_id: Optional[str] = None
    description: str
    created_at: datetime

    model_config = {"from_attributes": True}
