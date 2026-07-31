from __future__ import annotations

from typing import TypeVar

from app.agents.base import Agent
from app.services.crm import CRMService

AgentT = TypeVar("AgentT", bound=type[Agent])

AGENT_REGISTRY: dict[str, type[Agent]] = {}


def register_agent(agent_cls: AgentT) -> AgentT:
    """Class decorator: adding a new specialist agent is calling this on
    it, not branching orchestrator code — that's what makes the
    ecosystem self-growing."""
    AGENT_REGISTRY[agent_cls.name] = agent_cls
    return agent_cls


def get_agent(name: str, crm: CRMService) -> Agent:
    agent_cls = AGENT_REGISTRY.get(name)
    if agent_cls is None:
        raise KeyError(name)
    return agent_cls(crm)
