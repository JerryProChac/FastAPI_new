import uuid

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_crm
from app.schemas.company import CompanyCreate, CompanyRead, CompanyUpdate
from app.services.crm import CRMService

router = APIRouter(prefix="/companies", tags=["companies"])


@router.post("", response_model=CompanyRead, status_code=201)
def create_company(payload: CompanyCreate, crm: CRMService = Depends(get_crm)) -> CompanyRead:
    return crm.companies.create(**payload.model_dump())


@router.get("", response_model=list[CompanyRead])
def list_companies(
    limit: int = 100, offset: int = 0, crm: CRMService = Depends(get_crm)
) -> list[CompanyRead]:
    return crm.companies.list(limit=limit, offset=offset)


@router.get("/{company_id}", response_model=CompanyRead)
def get_company(company_id: uuid.UUID, crm: CRMService = Depends(get_crm)) -> CompanyRead:
    company = crm.companies.get(company_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Company not found")
    return company


@router.patch("/{company_id}", response_model=CompanyRead)
def update_company(
    company_id: uuid.UUID, payload: CompanyUpdate, crm: CRMService = Depends(get_crm)
) -> CompanyRead:
    company = crm.companies.get(company_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Company not found")
    return crm.companies.update(company, **payload.model_dump(exclude_unset=True))


@router.delete("/{company_id}", status_code=204)
def delete_company(company_id: uuid.UUID, crm: CRMService = Depends(get_crm)) -> None:
    company = crm.companies.get(company_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Company not found")
    crm.companies.delete(company)
