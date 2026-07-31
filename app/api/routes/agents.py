import uuid

from fastapi import APIRouter, Depends, HTTPException

from app.agents import AGENT_REGISTRY, get_agent
from app.api.deps import get_crm
from app.schemas.interaction import InteractionRead
from app.schemas.task import TaskRead
from app.services.crm import CRMService

router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("", response_model=list[str])
def list_agents() -> list[str]:
    return sorted(AGENT_REGISTRY)


@router.post("/{agent_name}/plan", response_model=list[TaskRead])
def run_agent_plan(agent_name: str, crm: CRMService = Depends(get_crm)) -> list[TaskRead]:
    try:
        agent = get_agent(agent_name, crm)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Unknown agent '{agent_name}'") from None
    return agent.plan()


@router.post("/{agent_name}/tasks/{task_id}/approve", response_model=InteractionRead)
def approve_agent_task(
    agent_name: str, task_id: uuid.UUID, crm: CRMService = Depends(get_crm)
) -> InteractionRead:
    try:
        agent = get_agent(agent_name, crm)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Unknown agent '{agent_name}'") from None

    task = crm.tasks.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")

    try:
        return agent.approve(task)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
