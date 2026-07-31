from __future__ import annotations

import logging

from apscheduler.schedulers.background import BackgroundScheduler

from app.core.db import SessionLocal
from app.learning.evaluator import run_learning_cycle
from app.services.crm import CRMService

logger = logging.getLogger(__name__)

scheduler = BackgroundScheduler()

_INACTIONABLE_STATUSES = {"healthy", "insufficient_data"}


def _run_learning_cycle_job() -> None:
    db = SessionLocal()
    try:
        results = run_learning_cycle(CRMService(db))
        acted = [r for r in results if r.status not in _INACTIONABLE_STATUSES]
        if acted:
            logger.info("learning cycle: %s", [(r.playbook_name, r.status) for r in acted])
    finally:
        db.close()


def start_scheduler(*, interval_minutes: int) -> None:
    if not scheduler.running:
        scheduler.add_job(
            _run_learning_cycle_job,
            "interval",
            minutes=interval_minutes,
            id="learning_cycle",
            replace_existing=True,
        )
        scheduler.start()


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
