from fastapi import APIRouter, Depends

from app.api.deps import get_crm
from app.learning.digest import weekly_digest
from app.learning.evaluator import run_learning_cycle
from app.schemas.learning import DigestRead, PlaybookEvaluationRead
from app.services.crm import CRMService

router = APIRouter(prefix="/learning", tags=["learning"])


@router.post("/run", response_model=list[PlaybookEvaluationRead])
def run_cycle(crm: CRMService = Depends(get_crm)) -> list[PlaybookEvaluationRead]:
    """Run the self-correcting loop once: promote/retire challengers and
    spin up new ones for underperforming playbooks. Meant to be called
    on a schedule (a cron hitting this endpoint) — no scheduler is
    wired into this backend yet."""
    return run_learning_cycle(crm)


@router.get("/digest", response_model=DigestRead)
def get_digest(crm: CRMService = Depends(get_crm)) -> DigestRead:
    return DigestRead(summary=weekly_digest(crm))
