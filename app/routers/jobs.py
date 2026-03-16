from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from app.templates_config import templates
from sqlmodel import Session, select

from app.database import get_session
from app.models.sync_job import SyncJob
from app.jobs.runner import enqueue_job

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("", response_class=HTMLResponse)
def job_list(request: Request, session: Session = Depends(get_session)):
    jobs = session.exec(
        select(SyncJob).order_by(SyncJob.created_at.desc()).limit(100)
    ).all()
    active = [j for j in jobs if j.status in ("running", "pending")]
    history = [j for j in jobs if j.status not in ("running", "pending")]
    return templates.TemplateResponse("jobs/list.html", {
        "request": request,
        "jobs": jobs,
        "active_jobs": active,
        "history_jobs": history,
    })


@router.post("/{job_id}/retry")
def retry_job(job_id: int, session: Session = Depends(get_session)):
    job = session.get(SyncJob, job_id)
    if job and job.status == "failed":
        import json
        scope = json.loads(job.scope_json) if job.scope_json else {}
        enqueue_job(job.job_type, scope)
    return RedirectResponse(url="/jobs", status_code=303)
