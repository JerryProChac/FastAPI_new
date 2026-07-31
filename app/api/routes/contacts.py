import uuid

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_crm
from app.schemas.contact import ContactCreate, ContactRead, ContactUpdate
from app.services.crm import CRMService

router = APIRouter(prefix="/contacts", tags=["contacts"])


@router.post("", response_model=ContactRead, status_code=201)
def create_contact(payload: ContactCreate, crm: CRMService = Depends(get_crm)) -> ContactRead:
    return crm.contacts.create(**payload.model_dump())


@router.get("", response_model=list[ContactRead])
def list_contacts(
    limit: int = 100, offset: int = 0, crm: CRMService = Depends(get_crm)
) -> list[ContactRead]:
    return crm.contacts.list(limit=limit, offset=offset)


@router.get("/{contact_id}", response_model=ContactRead)
def get_contact(contact_id: uuid.UUID, crm: CRMService = Depends(get_crm)) -> ContactRead:
    contact = crm.contacts.get(contact_id)
    if contact is None:
        raise HTTPException(status_code=404, detail="Contact not found")
    return contact


@router.patch("/{contact_id}", response_model=ContactRead)
def update_contact(
    contact_id: uuid.UUID, payload: ContactUpdate, crm: CRMService = Depends(get_crm)
) -> ContactRead:
    contact = crm.contacts.get(contact_id)
    if contact is None:
        raise HTTPException(status_code=404, detail="Contact not found")

    previous_stage = contact.relationship_stage
    updated = crm.contacts.update(contact, **payload.model_dump(exclude_unset=True))

    if updated.relationship_stage != previous_stage:
        crm.log_event(
            "contact.stage_changed",
            {
                "contact_id": str(updated.id),
                "from_stage": previous_stage,
                "to_stage": updated.relationship_stage,
            },
        )

    return updated


@router.delete("/{contact_id}", status_code=204)
def delete_contact(contact_id: uuid.UUID, crm: CRMService = Depends(get_crm)) -> None:
    contact = crm.contacts.get(contact_id)
    if contact is None:
        raise HTTPException(status_code=404, detail="Contact not found")
    crm.contacts.delete(contact)
