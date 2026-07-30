from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.services.crm import CRMService


def get_crm(db: Session = Depends(get_db)) -> CRMService:
    return CRMService(db)
