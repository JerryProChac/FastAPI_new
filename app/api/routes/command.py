from fastapi import APIRouter, Depends

from app.api.deps import get_crm
from app.command.interpreter import interpret_command
from app.command.schemas import CommandRequest, CommandResponse
from app.services.crm import CRMService

router = APIRouter(prefix="/command", tags=["command"])


@router.post("", response_model=CommandResponse)
def run_command(payload: CommandRequest, crm: CRMService = Depends(get_crm)) -> CommandResponse:
    """Single text-command surface for the whole ecosystem. Voice input
    is meant to sit in front of this unchanged — transcribe audio to
    text, POST it here, speak back `reply`."""
    return interpret_command(payload.text, crm)
