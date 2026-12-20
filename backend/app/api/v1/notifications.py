from math import ceil
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import NotFoundException
from app.models.auth import User
from app.models.commerce import Order, Product
from app.models.customer import Customer
from app.models.gold import GoldAccount
from app.models.system import ActivityLog, AuditLog, Notification
from app.permissions.rbac import get_scoped_customer_id, require_permission
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.staff import ActivityLogOut, NotificationOut

router = APIRouter(tags=["Notifications, Logs & Search"])


@router.get("/notifications")
def list_notifications(
    unread_only: bool = Query(default=False),
    limit: int = Query(default=30, ge=1, le=100),
    current_user: User = Depends(require_permission("notifications:read")),
    db: Session = Depends(get_db),
):
    query = db.query(Notification).filter(
        or_(Notification.user_id == None, Notification.user_id == current_user.id)
    )
    unread_count = query.filter(Notification.is_read == False).count()
    if unread_only:
        query = query.filter(Notification.is_read == False)
    items = query.order_by(Notification.id.desc()).limit(limit).all()
    return {
        "unread_count": unread_count,
        "items": [NotificationOut.model_validate(n) for n in items],
    }


@router.put("/notifications/{notification_id}/read", response_model=NotificationOut)
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(require_permission("notifications:read")),
    db: Session = Depends(get_db),
):
    notif = db.query(Notification).filter(Notification.id == notification_id).first()
    if not notif:
        raise NotFoundException("Notification")
    notif.is_read = True
    db.commit()
    db.refresh(notif)
    return NotificationOut.model_validate(notif)


@router.put("/notifications/read-all", response_model=MessageResponse)
def mark_all_notifications_read(
    current_user: User = Depends(require_permission("notifications:read")),
    db: Session = Depends(get_db),
):
    db.query(Notification).filter(
        or_(Notification.user_id == None, Notification.user_id == current_user.id),
        Notification.is_read == False,
    ).update({"is_read": True}, synchronize_session=False)
    db.commit()
    return MessageResponse(message="All notifications marked as read")


@router.get("/activity-logs", response_model=PaginatedResponse[ActivityLogOut])
def list_activity_logs(
    module: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    current_user: User = Depends(require_permission("activity_logs:read")),
    db: Session = Depends(get_db),
):
    query = db.query(ActivityLog)
    if module:
        query = query.filter(ActivityLog.module == module)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                ActivityLog.description.ilike(term),
                ActivityLog.action.ilike(term),
                ActivityLog.record_id.ilike(term),
                ActivityLog.user_email.ilike(term),
            )
        )
    total = query.count()
    items = query.order_by(ActivityLog.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[ActivityLogOut.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, ceil(total / page_size)),
    )


@router.get("/audit-logs")
def list_audit_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(require_permission("audit_logs:read")),
    db: Session = Depends(get_db),
):
    query = db.query(AuditLog)
    total = query.count()
    items = query.order_by(AuditLog.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": a.id,
                "user_id": a.user_id,
                "action": a.action,
                "entity_type": a.entity_type,
                "entity_id": a.entity_id,
                "before_state": a.before_state,
                "after_state": a.after_state,
                "created_at": a.created_at,
            }
            for a in items
        ],
    }


@router.get("/search")
def global_search(
    q: str = Query(min_length=2, max_length=100),
    current_user: User = Depends(require_permission("dashboard:read")),
    db: Session = Depends(get_db),
):
    term = f"%{q.strip()}%"
    scoped_cid = get_scoped_customer_id(current_user)

    customers_q = db.query(Customer).filter(
        Customer.is_deleted == False,
        or_(Customer.full_name.ilike(term), Customer.customer_code.ilike(term), Customer.mobile_number.ilike(term)),
    )
    if scoped_cid is not None:
        customers_q = customers_q.filter(Customer.id == scoped_cid)
    customers = customers_q.limit(5).all()

    accounts_q = db.query(GoldAccount).filter(GoldAccount.account_number.ilike(term))
    if scoped_cid is not None:
        accounts_q = accounts_q.filter(GoldAccount.customer_id == scoped_cid)
    accounts = accounts_q.limit(5).all()

    orders_q = db.query(Order).filter(Order.order_code.ilike(term))
    if scoped_cid is not None:
        orders_q = orders_q.filter(Order.customer_id == scoped_cid)
    orders = orders_q.limit(5).all()

    products = db.query(Product).filter(Product.is_deleted == False, Product.name.ilike(term)).limit(5).all()

    return {
        "customers": [{"id": c.id, "code": c.customer_code, "name": c.full_name, "link": f"/customers/{c.id}"} for c in customers],
        "gold_accounts": [{"id": a.id, "code": a.account_number, "name": a.account_type, "link": f"/gold-accounts/{a.id}"} for a in accounts],
        "orders": [{"id": o.id, "code": o.order_code, "name": o.order_type, "link": f"/orders/{o.id}"} for o in orders],
        "products": [{"id": p.id, "code": p.product_code, "name": p.name, "link": "/products"} for p in products],
    }
