"""
Background job scheduler (APScheduler, in-process).

Jobs are registered by feature modules through `register_job`. The scheduler is not
started in tests (ENVIRONMENT == "test") or when SCHEDULER_ENABLED is false.
"""

import logging
import os
from typing import Callable, List, Tuple

from app.core.config import settings

logger = logging.getLogger("argus.scheduler")

_scheduler = None
_jobs: List[Tuple[str, Callable, dict]] = []


def register_job(job_id: str, func: Callable, **trigger_kwargs) -> None:
    """Register an interval job, e.g. register_job("x", fn, hours=24)."""
    _jobs.append((job_id, func, trigger_kwargs))


def _enabled() -> bool:
    if settings.ENVIRONMENT == "test":
        return False
    return os.getenv("SCHEDULER_ENABLED", "true").lower() not in ("0", "false", "no")


def start_scheduler() -> None:
    global _scheduler
    if _scheduler is not None or not _enabled():
        return
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
    except ImportError:
        logger.warning("APScheduler not installed; background jobs disabled.")
        return

    # Import modules that register jobs.
    try:
        import app.services.regulatory_monitor  # noqa: F401
    except Exception as exc:  # a broken job module must not stop the API
        logger.warning("Regulatory monitor not loaded: %s", type(exc).__name__)

    _scheduler = BackgroundScheduler(timezone="UTC", job_defaults={"coalesce": True, "max_instances": 1})
    for job_id, func, trigger_kwargs in _jobs:
        _scheduler.add_job(func, "interval", id=job_id, replace_existing=True, **trigger_kwargs)
    _scheduler.start()
    logger.info("Scheduler started with %d job(s).", len(_jobs))


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None


def scheduled_jobs() -> list:
    if _scheduler is None:
        return []
    return [{"id": j.id, "next_run": j.next_run_time.isoformat() if j.next_run_time else None}
            for j in _scheduler.get_jobs()]
