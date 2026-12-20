from fastapi import APIRouter, Depends, HTTPException, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.auth import User
from app.permissions.rbac import get_current_user, get_user_permissions
from app.schemas.auth import LoginRequest, PasswordChangeRequest, RefreshRequest, TokenResponse, UserOut
from app.schemas.common import MessageResponse
from app.services.audit_service import log_activity

router = APIRouter(prefix="/auth", tags=["Authentication"])
limiter = Limiter(key_func=get_remote_address)
settings = get_settings()


def _serialize_user(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        mobile_number=user.mobile_number,
        role_name=user.role.name if user.role else "Customer",
        role_display_name=user.role.display_name if user.role else "Customer",
        is_active=user.is_active,
        is_demo=user.is_demo,
        customer_id=user.customer_profile.id if user.customer_profile else None,
        staff_id=user.staff_profile.id if user.staff_profile else None,
        permissions=sorted(get_user_permissions(user)),
    )


@router.post("/login", response_model=TokenResponse)
@limiter.limit("20/minute")
def login(request: Request, payload: LoginRequest, db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .options(joinedload(User.role), joinedload(User.customer_profile), joinedload(User.staff_profile))
        .filter(User.email == payload.email.lower().strip())
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Contact administrator.",
        )

    access_token = create_access_token(
        str(user.id),
        extra_claims={"role": user.role.name if user.role else "Customer", "email": user.email},
    )
    refresh_token = create_refresh_token(str(user.id))

    log_activity(
        db,
        user=user,
        action="Login",
        module="Auth",
        record_id=str(user.id),
        description=f"User {user.email} signed in",
    )
    db.commit()

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=_serialize_user(user),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshRequest, db: Session = Depends(get_db)):
    try:
        decoded = decode_token(payload.refresh_token)
        if decoded.get("type") != "refresh":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
        user_id = int(decoded["sub"])
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token")

    user = (
        db.query(User)
        .options(joinedload(User.role), joinedload(User.customer_profile), joinedload(User.staff_profile))
        .filter(User.id == user_id, User.is_active == True)
        .first()
    )
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    new_access = create_access_token(
        str(user.id),
        extra_claims={"role": user.role.name if user.role else "Customer", "email": user.email},
    )
    new_refresh = create_refresh_token(str(user.id))
    return TokenResponse(
        access_token=new_access,
        refresh_token=new_refresh,
        user=_serialize_user(user),
    )


@router.post("/logout", response_model=MessageResponse)
def logout(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    log_activity(
        db,
        user=current_user,
        action="Logout",
        module="Auth",
        record_id=str(current_user.id),
        description=f"User {current_user.email} signed out",
    )
    db.commit()
    return MessageResponse(message="Logged out successfully")


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return _serialize_user(current_user)


@router.post("/change-password", response_model=MessageResponse)
def change_password(
    payload: PasswordChangeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    current_user.password_hash = hash_password(payload.new_password)
    current_user.must_change_password = False
    db.commit()
    return MessageResponse(message="Password updated successfully")


@router.get("/demo-accounts")
def get_demo_accounts():
    if settings.ENVIRONMENT != "development":
        return {"enabled": False, "accounts": []}
    return {
        "enabled": True,
        "demo_password": settings.DEMO_USER_PASSWORD,
        "accounts": [
            {"role": "Super Admin", "email": "admin@demo.com", "label": "Super Admin (Full Access)"},
            {"role": "Admin", "email": "manager@demo.com", "label": "Admin (Operations & Finance)"},
            {"role": "Operation Staff", "email": "operations@demo.com", "label": "Operation Staff"},
            {"role": "Finance Staff", "email": "finance@demo.com", "label": "Finance Staff"},
            {"role": "Customer", "email": "customer@demo.com", "label": "Customer (Own Data Only)"},
        ],
    }
