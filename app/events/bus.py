from __future__ import annotations

from collections import defaultdict
from typing import TYPE_CHECKING, Callable, TypeVar

if TYPE_CHECKING:
    from app.services.crm import CRMService

EventHandler = Callable[["CRMService", dict], None]
F = TypeVar("F", bound=EventHandler)

_HANDLERS: dict[str, list[EventHandler]] = defaultdict(list)


def on(event_type: str) -> Callable[[F], F]:
    """Register a handler to run whenever `event_type` is logged via
    CRMService.log_event.

    This is the seam that lets the ecosystem react to things happening —
    a lead replies, a contact's stage changes — instead of only finding
    out on an agent's next plan() poll. Handlers are plain functions,
    not bound to any particular agent instance, since dispatch happens
    from inside CRMService.log_event, independent of any one request's
    agent instantiation.
    """

    def decorator(fn: F) -> F:
        _HANDLERS[event_type].append(fn)
        return fn

    return decorator


def dispatch(event_type: str, payload: dict, crm: CRMService) -> None:
    for handler in _HANDLERS.get(event_type, []):
        handler(crm, payload)
