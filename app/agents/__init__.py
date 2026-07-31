from app.agents import hr, sales  # noqa: F401  (import registers them with AGENT_REGISTRY)
from app.agents.registry import AGENT_REGISTRY, get_agent, register_agent

__all__ = ["AGENT_REGISTRY", "get_agent", "register_agent"]
