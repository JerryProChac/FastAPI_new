from fastapi import APIRouter, Depends

from app.api.deps import get_crm
from app.schemas.audit_log import AuditLogRead
from app.services.crm import CRMService

router = APIRouter(prefix="/audit-logs", tags=["audit-logs"])


@router.get("", response_model=list[AuditLogRead])
def list_audit_logs(
    limit: int = 100, offset: int = 0, crm: CRMService = Depends(get_crm)
) -> list[AuditLogRead]:
    return crm.audit_logs.list(limit=limit, offset=offset)
