"""Serial background job runner.

Jobs are executed one at a time in a FIFO queue.  A background thread picks
the next pending job from the database every second and executes it.  This
keeps the implementation simple and avoids state collisions between sync and
relearn tasks.
"""
import json
import logging
import threading
import time
from datetime import datetime
from typing import Optional

from sqlmodel import Session, select

from app.database import get_engine
from app.models.sync_job import SyncJob

logger = logging.getLogger(__name__)

_runner_thread: Optional[threading.Thread] = None
_stop_event = threading.Event()


def _run_loop():
    from app.jobs.handlers import dispatch

    while not _stop_event.is_set():
        try:
            engine = get_engine()
            with Session(engine) as session:
                job = session.exec(
                    select(SyncJob)
                    .where(SyncJob.status == "pending")
                    .order_by(SyncJob.created_at)
                    .limit(1)
                ).first()

                if job is None:
                    _stop_event.wait(timeout=2)
                    continue

                job.status = "running"
                job.started_at = datetime.utcnow()
                session.add(job)
                session.commit()
                job_id = job.id
                job_type = job.job_type
                scope = json.loads(job.scope_json) if job.scope_json else {}

            logger.info("Starting job #%s type=%s scope=%s", job_id, job_type, scope)
            summary, error = dispatch(job_type, scope)

            with Session(engine) as session:
                job = session.get(SyncJob, job_id)
                if job:
                    job.status = "completed" if error is None else "failed"
                    job.finished_at = datetime.utcnow()
                    job.summary = summary
                    job.error_message = error
                    session.add(job)
                    session.commit()

            if error:
                logger.error("Job #%s failed: %s", job_id, error)
            else:
                logger.info("Job #%s completed: %s", job_id, summary)

        except Exception as exc:
            logger.exception("Unexpected error in job runner: %s", exc)
            time.sleep(5)


def _reset_stale_jobs():
    """On startup, reset any jobs left in 'running' state (crashed from prior process)."""
    engine = get_engine()
    with Session(engine) as session:
        stale = session.exec(
            select(SyncJob).where(SyncJob.status == "running")
        ).all()
        for job in stale:
            job.status = "pending"
            job.started_at = None
            session.add(job)
        if stale:
            session.commit()
            logger.warning("Reset %d stale running job(s) to pending", len(stale))


def start_runner():
    global _runner_thread
    if _runner_thread is not None and _runner_thread.is_alive():
        logger.warning("Job runner already running, skip duplicate start")
        return
    _reset_stale_jobs()
    _stop_event.clear()
    _runner_thread = threading.Thread(target=_run_loop, daemon=True, name="job-runner")
    _runner_thread.start()
    logger.info("Job runner started")


def stop_runner():
    _stop_event.set()
    if _runner_thread:
        _runner_thread.join(timeout=10)
    logger.info("Job runner stopped")


def enqueue_job(job_type: str, scope: dict) -> SyncJob:
    """Create and persist a new pending job, returns the job object."""
    engine = get_engine()
    with Session(engine) as session:
        job = SyncJob(
            job_type=job_type,
            status="pending",
            scope_json=json.dumps(scope),
        )
        session.add(job)
        session.commit()
        session.refresh(job)
        return job
