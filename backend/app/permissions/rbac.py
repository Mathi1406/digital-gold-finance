from typing import Callable, Iterable, Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.exceptions import ForbiddenException
from app.core.security import decode_token
from app.models.auth import Role, RolePermission, User

bearer_scheme = HTTPBearer(auto_error=False)

ROLE_SUPER_ADMIN = "Super Admin"
ROLE_ADMIN = "Admin"
ROLE_OPERATION_STAFF = "Operation Staff"
ROLE_FINANCE_STAFF = "Finance Staff"
ROLE_CUSTOMER = "Customer"

STAFF_ROLES = {ROLE_SUPER_ADMIN, ROLE_ADMIN, ROLE_OPERATION_STAFF, ROLE_FINANCE_STAFF}
ADMIN_ROLES = {ROLE_SUPER_ADMIN, ROLE_ADMIN}

# Canonical permission matrix
ROLE_PERMISSIONS_MAP: dict[str, list[str]] = {
    ROLE_SUPER_ADMIN: [
        "dashboard:read",
        "customers:read", "customers:write", "customers:delete",
        "gold_accounts:read", "gold_accounts:write", "gold_accounts:adjust",
        "gold_rates:read", "gold_rates:write",
        "products:read", "products:write", "products:delete",
        "orders:read", "orders:write", "orders:approve", "orders:reverse",
        "payments:read", "payments:write", "payments:reconcile",
        "schemes:read", "schemes:write", "schemes:enrol", "schemes:redeem",
        "staff:read", "staff:write",
        "roles:read", "roles:write",
        "reports:read", "reports:finance",
        "notifications:read", "activity_logs:read", "audit_logs:read",
        "settings:manage",
    ],
    ROLE_ADMIN: [
        "dashboard:read",
        "customers:read", "customers:write", "customers:delete",
        "gold_accounts:read", "gold_accounts:write", "gold_accounts:adjust",
        "gold_rates:read", "gold_rates:write",
        "products:read", "products:write", "products:delete",
        "orders:read", "orders:write", "orders:approve", "orders:reverse",
        "payments:read", "payments:write",
        "schemes:read", "schemes:write", "schemes:enrol", "schemes:redeem",
        "staff:read",
        "reports:read", "reports:finance",
        "notifications:read", "activity_logs:read",
    ],
    ROLE_OPERATION_STAFF: [
        "dashboard:read",
        "customers:read", "customers:write",
        "gold_accounts:read", "gold_accounts:write",
        "gold_rates:read",
        "products:read",
        "orders:read", "orders:write",
        "payments:read",
        "schemes:read", "schemes:enrol",
        "notifications:read", "activity_logs:read",
    ],
    ROLE_FINANCE_STAFF: [
        "dashboard:read",
        "customers:read",
        "gold_accounts:read",
        "gold_rates:read",
        "orders:read",
        "payments:read", "payments:write", "payments:reconcile",
        "schemes:read",
        "reports:read", "reports:finance",
        "notifications:read", "activity_logs:read",
    ],
    ROLE_CUSTOMER: [
        "customers:read_own",
        "gold_accounts:read_own",
        "gold_rates:read",
        "products:read",
        "orders:read_own", "orders:write_own",
        "payments:read_own", "payments:write_own",
        "schemes:read", "schemes:read_own",
        "notifications:read",
    ],
}


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_token(credentials.credentials)
        if payload.get("type") != "access":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")
        user_id = int(payload["sub"])
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = (
        db.query(User)
        .options(
            joinedload(User.role).joinedload(Role.role_permissions).joinedload(RolePermission.permission),
            joinedload(User.customer_profile),
            joinedload(User.staff_profile),
        )
        .filter(User.id == user_id)
        .first()
    )
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Inactive or missing user")
    return user


def get_user_permissions(user: User) -> set[str]:
    if not user.role:
        return set()
    db_perms = {rp.permission.code for rp in user.role.role_permissions if rp.permission}
    if not db_perms:
        db_perms = set(ROLE_PERMISSIONS_MAP.get(user.role.name, []))

    # Customer accounts must never inherit the employee executive dashboard permission,
    # including when an existing database still contains the legacy seeded permission.
    if is_customer_user(user):
        db_perms.discard("dashboard:read")

    return db_perms


def require_roles(allowed_roles: Iterable[str]) -> Callable:
    allowed = set(allowed_roles)

    def _dependency(current_user: User = Depends(get_current_user)) -> User:
        role_name = current_user.role.name if current_user.role else ""
        if role_name not in allowed:
            raise ForbiddenException(f"Role '{role_name}' is not authorized for this operation")
        return current_user

    return _dependency


def require_permission(*required_perms: str) -> Callable:
    def _dependency(current_user: User = Depends(get_current_user)) -> User:
        user_perms = get_user_permissions(current_user)
        if not any(perm in user_perms for perm in required_perms):
            raise ForbiddenException(f"Missing required permission: {', '.join(required_perms)}")
        return current_user

    return _dependency


def is_customer_user(user: User) -> bool:
    return bool(user.role and user.role.name == ROLE_CUSTOMER)


def get_scoped_customer_id(user: User) -> Optional[int]:
    """Returns the customer_id if the user is a Customer, otherwise None."""
    if is_customer_user(user):
        if not user.customer_profile:
            raise ForbiddenException("Customer profile is not linked to this account")
        return user.customer_profile.id
    return None
