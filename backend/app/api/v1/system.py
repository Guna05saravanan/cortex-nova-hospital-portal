from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import text
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.audit import RecordAccessLog
from app.models.user import User, UserRole

router = APIRouter(tags=["System"])


@router.get("/health")
def health_check() -> dict[str, str]:
    """Liveness check: confirms the FastAPI service is reachable."""
    return {
        "status": "ok",
        "service": "cortex-nova-hospital-api",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/ready")
def readiness_check(db: Session = Depends(get_db)) -> dict[str, str]:
    """Readiness check: confirms database connectivity (Neon PostgreSQL)."""
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable",
        ) from exc
    return {
        "status": "ready",
        "database": "connected",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _current_user: User = Depends(require_roles(UserRole.CHIEF_DOCTOR)),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return hospital-side audit logs (Chief Doctor only)."""
    total = db.query(RecordAccessLog).count()
    logs = (
        db.query(RecordAccessLog)
        .options(joinedload(RecordAccessLog.user))
        .order_by(RecordAccessLog.timestamp.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [
            {
                "id": str(log.id),
                "user_id": str(log.user_id) if log.user_id else None,
                "user_name": log.user.full_name if log.user else None,
                "user_role": log.user.role.value if log.user else None,
                "clinical_record_id": str(log.clinical_record_id) if log.clinical_record_id else None,
                "action": log.action.value,
                "ip_address": log.ip_address,
                "details": log.details,
                "timestamp": log.timestamp.isoformat(),
            }
            for log in logs
        ],
    }
