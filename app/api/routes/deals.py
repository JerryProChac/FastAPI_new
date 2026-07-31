import uuid

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_crm
from app.schemas.deal import DealCreate, DealRead, DealUpdate
from app.services.crm import CRMService

router = APIRouter(prefix="/deals", tags=["deals"])


@router.post("", response_model=DealRead, status_code=201)
def create_deal(payload: DealCreate, crm: CRMService = Depends(get_crm)) -> DealRead:
    return crm.deals.create(**payload.model_dump())


@router.get("", response_model=list[DealRead])
def list_deals(limit: int = 100, offset: int = 0, crm: CRMService = Depends(get_crm)) -> list[DealRead]:
    return crm.deals.list(limit=limit, offset=offset)


@router.get("/{deal_id}", response_model=DealRead)
def get_deal(deal_id: uuid.UUID, crm: CRMService = Depends(get_crm)) -> DealRead:
    deal = crm.deals.get(deal_id)
    if deal is None:
        raise HTTPException(status_code=404, detail="Deal not found")
    return deal


@router.patch("/{deal_id}", response_model=DealRead)
def update_deal(deal_id: uuid.UUID, payload: DealUpdate, crm: CRMService = Depends(get_crm)) -> DealRead:
    deal = crm.deals.get(deal_id)
    if deal is None:
        raise HTTPException(status_code=404, detail="Deal not found")

    previous_stage = deal.stage
    updated = crm.deals.update(deal, **payload.model_dump(exclude_unset=True))

    if updated.stage != previous_stage:
        crm.log_event(
            "deal.stage_changed",
            {
                "deal_id": str(updated.id),
                "from_stage": previous_stage.value,
                "to_stage": updated.stage.value,
            },
        )

    return updated


@router.delete("/{deal_id}", status_code=204)
def delete_deal(deal_id: uuid.UUID, crm: CRMService = Depends(get_crm)) -> None:
    deal = crm.deals.get(deal_id)
    if deal is None:
        raise HTTPException(status_code=404, detail="Deal not found")
    crm.deals.delete(deal)
