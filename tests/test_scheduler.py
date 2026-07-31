from sqlalchemy.orm import sessionmaker

from app.core import scheduler as scheduler_module


def test_run_learning_cycle_job_executes_without_error(
    db_session_factory: sessionmaker, monkeypatch
) -> None:
    monkeypatch.setattr(scheduler_module, "SessionLocal", db_session_factory)
    scheduler_module._run_learning_cycle_job()  # should not raise, even with no playbooks yet


def test_start_and_stop_scheduler_registers_and_clears_the_job() -> None:
    assert not scheduler_module.scheduler.running
    try:
        scheduler_module.start_scheduler(interval_minutes=60)
        assert scheduler_module.scheduler.running
        assert any(job.id == "learning_cycle" for job in scheduler_module.scheduler.get_jobs())
    finally:
        scheduler_module.stop_scheduler()
    assert not scheduler_module.scheduler.running
