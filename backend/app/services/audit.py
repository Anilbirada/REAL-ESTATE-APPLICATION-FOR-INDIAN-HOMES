from typing import Optional
from sqlalchemy.orm import Session
from app.models.system import AuditLog, Notification


def log_audit(
    db: Session,
    *,
    user_id: Optional[int],
    action: str,
    entity_type: str,
    entity_id: Optional[str | int] = None,
    details: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        details=details,
        ip_address=ip_address,
    )
    db.add(entry)
    return entry


def send_notification(
    db: Session,
    *,
    user_id: int,
    event_type: str,
    title: str,
    message: str,
    action_url: Optional[str] = None,
    channel: str = "in_app",
) -> Notification:
    notif = Notification(
        user_id=user_id,
        event_type=event_type,
        channel=channel,
        title=title,
        message=message,
        action_url=action_url,
        delivery_status="delivered" if channel == "in_app" else "queued",
    )
    db.add(notif)
    return notif
