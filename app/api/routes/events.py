from fastapi import APIRouter, Depends

from app.api.deps import get_crm
from app.schemas.event import EventCreate, EventRead
from app.services.crm import CRMService

router = APIRouter(prefix="/events", tags=["events"])


@router.post("", response_model=EventRead, status_code=201)
def create_event(payload: EventCreate, crm: CRMService = Depends(get_crm)) -> EventRead:
    return crm.log_event(payload.type, payload.payload)


@router.get("", response_model=list[EventRead])
def list_events(limit: int = 100, offset: int = 0, crm: CRMService = Depends(get_crm)) -> list[EventRead]:
    return crm.events.list(limit=limit, offset=offset)
