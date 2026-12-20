import json
from typing import Any, Optional
from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.system import ActivityLog, AuditLog, Notification


def log_activity(
    db: Session,
    *,
    user: Optional[User],
    action: str,
    module: str,
    record_id: Optional[str] = None,
    description: str,
) -> ActivityLog:
    entry = ActivityLog(
        user_id=user.id if user else None,
        user_email=user.email if user else None,
        action=action,
        module=module,
        record_id=str(record_id) if record_id is not None else None,
        description=description,
    )
    db.add(entry)
    return entry


def log_audit(
    db: Session,
    *,
    user: Optional[User],
    action: str,
    entity_type: str,
    entity_id: Any,
    before_state: Optional[dict[str, Any]] = None,
    after_state: Optional[dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user.id if user else None,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        before_state=json.dumps(before_state, default=str) if before_state else None,
        after_state=json.dumps(after_state, default=str) if after_state else None,
        ip_address=ip_address,
    )
    db.add(entry)
    return entry


def create_notification(
    db: Session,
    *,
    title: str,
    message: str,
    category: str = "System",
    severity: str = "info",
    user_id: Optional[int] = None,
    link: Optional[str] = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        title=title,
        message=message,
        category=category,
        severity=severity,
        link=link,
    )
    db.add(notif)
    return notif
