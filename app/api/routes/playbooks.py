import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from app.api.deps import get_crm
from app.models import PlaybookVersion
from app.schemas.playbook import (
    PlaybookCreate,
    PlaybookRead,
    PlaybookVersionCreate,
    PlaybookVersionRead,
)
from app.services.crm import CRMService

router = APIRouter(prefix="/playbooks", tags=["playbooks"])


@router.post("", response_model=PlaybookRead, status_code=201)
def create_playbook(payload: PlaybookCreate, crm: CRMService = Depends(get_crm)) -> PlaybookRead:
    return crm.playbooks.create(**payload.model_dump())


@router.get("", response_model=list[PlaybookRead])
def list_playbooks(
    limit: int = 100, offset: int = 0, crm: CRMService = Depends(get_crm)
) -> list[PlaybookRead]:
    return crm.playbooks.list(limit=limit, offset=offset)


@router.get("/{playbook_id}", response_model=PlaybookRead)
def get_playbook(playbook_id: uuid.UUID, crm: CRMService = Depends(get_crm)) -> PlaybookRead:
    playbook = crm.playbooks.get(playbook_id)
    if playbook is None:
        raise HTTPException(status_code=404, detail="Playbook not found")
    return playbook


@router.post("/{playbook_id}/versions", response_model=PlaybookVersionRead, status_code=201)
def create_playbook_version(
    playbook_id: uuid.UUID, payload: PlaybookVersionCreate, crm: CRMService = Depends(get_crm)
) -> PlaybookVersionRead:
    playbook = crm.playbooks.get(playbook_id)
    if playbook is None:
        raise HTTPException(status_code=404, detail="Playbook not found")

    next_version = len(playbook.versions) + 1
    is_first = next_version == 1
    return crm.playbook_versions.create(
        playbook_id=playbook_id,
        version=next_version,
        prompt=payload.prompt,
        is_active=is_first,
    )


@router.get("/{playbook_id}/versions", response_model=list[PlaybookVersionRead])
def list_playbook_versions(
    playbook_id: uuid.UUID, crm: CRMService = Depends(get_crm)
) -> list[PlaybookVersionRead]:
    stmt = (
        select(PlaybookVersion)
        .where(PlaybookVersion.playbook_id == playbook_id)
        .order_by(PlaybookVersion.version)
    )
    return list(crm.db.scalars(stmt))


@router.post(
    "/{playbook_id}/versions/{version_id}/activate", response_model=PlaybookVersionRead
)
def activate_playbook_version(
    playbook_id: uuid.UUID, version_id: uuid.UUID, crm: CRMService = Depends(get_crm)
) -> PlaybookVersionRead:
    """Promote a challenger version to active, demoting the incumbent.

    This is the manual lever behind the self-correcting loop: once a
    challenger playbook version beats the incumbent's success rate by
    the agreed margin, this is the call that makes it live.
    """
    target = crm.playbook_versions.get(version_id)
    if target is None or target.playbook_id != playbook_id:
        raise HTTPException(status_code=404, detail="Playbook version not found")

    stmt = select(PlaybookVersion).where(PlaybookVersion.playbook_id == playbook_id)
    for version in crm.db.scalars(stmt):
        version.is_active = version.id == version_id
    crm.db.commit()
    crm.db.refresh(target)
    return target
