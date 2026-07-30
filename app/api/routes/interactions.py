from fastapi import APIRouter, Depends

from app.api.deps import get_crm
from app.schemas.interaction import InteractionCreate, InteractionRead
from app.services.crm import CRMService

router = APIRouter(prefix="/interactions", tags=["interactions"])


@router.post("", response_model=InteractionRead, status_code=201)
def log_interaction(payload: InteractionCreate, crm: CRMService = Depends(get_crm)) -> InteractionRead:
    return crm.log_interaction(**payload.model_dump())


@router.get("", response_model=list[InteractionRead])
def list_interactions(
    limit: int = 100, offset: int = 0, crm: CRMService = Depends(get_crm)
) -> list[InteractionRead]:
    return crm.interactions.list(limit=limit, offset=offset)
