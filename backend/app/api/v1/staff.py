from datetime import date
from math import ceil
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import ConflictException, NotFoundException
from app.core.security import hash_password
from app.models.auth import Permission, Role, RolePermission, User
from app.models.customer import Customer
from app.models.organization import Branch, Staff
from app.permissions.rbac import require_permission
from app.schemas.common import PaginatedResponse
from app.schemas.staff import BranchOut, StaffCreate, StaffOut, StaffUpdate
from app.services.audit_service import log_activity
from app.utils.formatters import next_code

router = APIRouter(prefix="/staff", tags=["Staff & Roles"])
settings = get_settings()


def _serialize_staff(s: Staff, db: Session) -> StaffOut:
    cnt = db.query(func.count(Customer.id)).filter(Customer.assigned_staff_id == s.id, Customer.is_deleted == False).scalar() or 0
    return StaffOut(
        id=s.id,
        staff_code=s.staff_code,
        user_id=s.user_id,
        full_name=s.full_name,
        email=s.email,
        mobile_number=s.mobile_number,
        role_name=s.user.role.name if (s.user and s.user.role) else "Operation Staff",
        department=s.department,
        branch_id=s.branch_id,
        branch_name=s.branch.name if s.branch else None,
        joining_date=s.joining_date,
        status=s.status,
        assigned_customers_count=cnt,
        created_at=s.created_at,
    )


@router.get("/branches", response_model=list[BranchOut])
def list_branches(
    current_user: User = Depends(require_permission("staff:read", "dashboard:read")),
    db: Session = Depends(get_db),
):
    return db.query(Branch).order_by(Branch.id.asc()).all()


@router.get("/roles")
def list_roles_and_permissions(
    current_user: User = Depends(require_permission("roles:read", "staff:read")),
    db: Session = Depends(get_db),
):
    roles = (
        db.query(Role)
        .options(joinedload(Role.role_permissions).joinedload(RolePermission.permission))
        .order_by(Role.id.asc())
        .all()
    )
    all_perms = db.query(Permission).order_by(Permission.module.asc(), Permission.code.asc()).all()
    return {
        "roles": [
            {
                "id": r.id,
                "name": r.name,
                "display_name": r.display_name,
                "description": r.description,
                "permissions": [rp.permission.code for rp in r.role_permissions if rp.permission],
            }
            for r in roles
        ],
        "permissions": [
            {"id": p.id, "code": p.code, "module": p.module, "description": p.description}
            for p in all_perms
        ],
    }


@router.get("", response_model=PaginatedResponse[StaffOut])
def list_staff(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_permission("staff:read")),
    db: Session = Depends(get_db),
):
    query = db.query(Staff).options(joinedload(Staff.user).joinedload(User.role), joinedload(Staff.branch))
    if search:
        term = f"%{search.strip()}%"
        query = query.filter((Staff.full_name.ilike(term)) | (Staff.staff_code.ilike(term)) | (Staff.email.ilike(term)))
    if status_filter:
        query = query.filter(Staff.status == status_filter)
    total = query.count()
    items = query.order_by(Staff.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[_serialize_staff(s, db) for s in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, ceil(total / page_size)),
    )


@router.post("", response_model=StaffOut, status_code=201)
def create_staff(
    payload: StaffCreate,
    current_user: User = Depends(require_permission("staff:write")),
    db: Session = Depends(get_db),
):
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise ConflictException("Email is already registered")
    role = db.query(Role).filter(Role.name == payload.role_name).first()
    if not role:
        raise NotFoundException("Role")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        mobile_number=payload.mobile_number.strip(),
        password_hash=hash_password(payload.password or settings.DEMO_USER_PASSWORD),
        role_id=role.id,
        is_active=(payload.status == "Active"),
        is_demo=False,
    )
    db.add(user)
    db.flush()

    max_id = db.query(func.max(Staff.id)).scalar()
    staff = Staff(
        staff_code=next_code("STF", max_id, 4),
        user_id=user.id,
        branch_id=payload.branch_id,
        full_name=payload.full_name.strip(),
        email=email,
        mobile_number=payload.mobile_number.strip(),
        department=payload.department,
        joining_date=payload.joining_date or date.today(),
        status=payload.status,
    )
    db.add(staff)
    db.flush()
    log_activity(
        db,
        user=current_user,
        action="Create Staff",
        module="Staff",
        record_id=staff.staff_code,
        description=f"Added staff {staff.full_name} ({role.name})",
    )
    db.commit()
    db.refresh(staff)
    return _serialize_staff(staff, db)


@router.put("/{staff_id}", response_model=StaffOut)
def update_staff(
    staff_id: int,
    payload: StaffUpdate,
    current_user: User = Depends(require_permission("staff:write")),
    db: Session = Depends(get_db),
):
    staff = db.query(Staff).options(joinedload(Staff.user)).filter(Staff.id == staff_id).first()
    if not staff:
        raise NotFoundException("Staff")

    if payload.full_name is not None:
        staff.full_name = payload.full_name
        staff.user.full_name = payload.full_name
    if payload.mobile_number is not None:
        staff.mobile_number = payload.mobile_number
        staff.user.mobile_number = payload.mobile_number
    if payload.department is not None:
        staff.department = payload.department
    if payload.branch_id is not None:
        staff.branch_id = payload.branch_id
    if payload.status is not None:
        staff.status = payload.status
        staff.user.is_active = (payload.status == "Active")
    if payload.role_name is not None:
        role = db.query(Role).filter(Role.name == payload.role_name).first()
        if not role:
            raise NotFoundException("Role")
        staff.user.role_id = role.id

    log_activity(
        db,
        user=current_user,
        action="Update Staff",
        module="Staff",
        record_id=staff.staff_code,
        description=f"Updated staff {staff.full_name} ({staff.status})",
    )
    db.commit()
    db.refresh(staff)
    return _serialize_staff(staff, db)
