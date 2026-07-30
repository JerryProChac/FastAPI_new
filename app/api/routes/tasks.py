import uuid

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_crm
from app.schemas.task import TaskComplete, TaskCreate, TaskRead, TaskUpdate
from app.services.crm import CRMService

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.post("", response_model=TaskRead, status_code=201)
def create_task(payload: TaskCreate, crm: CRMService = Depends(get_crm)) -> TaskRead:
    return crm.create_task(**payload.model_dump())


@router.get("", response_model=list[TaskRead])
def list_tasks(limit: int = 100, offset: int = 0, crm: CRMService = Depends(get_crm)) -> list[TaskRead]:
    return crm.tasks.list(limit=limit, offset=offset)


@router.get("/worklist", response_model=list[TaskRead])
def get_worklist(limit: int = 20, crm: CRMService = Depends(get_crm)) -> list[TaskRead]:
    """The ranked "who to call, when, what to do" queue."""
    return crm.worklist(limit=limit)


@router.get("/{task_id}", response_model=TaskRead)
def get_task(task_id: uuid.UUID, crm: CRMService = Depends(get_crm)) -> TaskRead:
    task = crm.tasks.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@router.patch("/{task_id}", response_model=TaskRead)
def update_task(task_id: uuid.UUID, payload: TaskUpdate, crm: CRMService = Depends(get_crm)) -> TaskRead:
    task = crm.tasks.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return crm.tasks.update(task, **payload.model_dump(exclude_unset=True))


@router.post("/{task_id}/complete", response_model=TaskRead)
def complete_task(
    task_id: uuid.UUID, payload: TaskComplete, crm: CRMService = Depends(get_crm)
) -> TaskRead:
    task = crm.tasks.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return crm.complete_task(task, outcome=payload.outcome)


@router.delete("/{task_id}", status_code=204)
def delete_task(task_id: uuid.UUID, crm: CRMService = Depends(get_crm)) -> None:
    task = crm.tasks.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    crm.tasks.delete(task)
