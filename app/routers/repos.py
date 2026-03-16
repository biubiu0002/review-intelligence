from fastapi import APIRouter, Request, Form, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from app.templates_config import templates
from pathlib import Path
from sqlmodel import Session, select

from app.database import get_session
from app.models.repository import Repository
from app.models.sync_job import SyncCheckpoint
from app.models.review_record import ReviewRecord
from app.models.norm_candidate import NormCandidate
from app.jobs.runner import enqueue_job
from app.services.github_client import GitHubClient
from app.config import get_settings

router = APIRouter(prefix="/repos", tags=["repos"])


@router.get("", response_class=HTMLResponse)
def repo_list(request: Request, session: Session = Depends(get_session)):
    repos = session.exec(select(Repository)).all()
    repo_data = []
    for r in repos:
        cp = session.exec(
            select(SyncCheckpoint).where(SyncCheckpoint.repo_id == r.id)
        ).first()
        record_count = len(session.exec(
            select(ReviewRecord).where(ReviewRecord.repo_id == r.id)
        ).all())
        candidate_count = len(session.exec(
            select(NormCandidate).where(NormCandidate.repo_id == r.id)
        ).all())
        repo_data.append({
            "repo": r,
            "checkpoint": cp,
            "record_count": record_count,
            "candidate_count": candidate_count,
        })
    return templates.TemplateResponse("repos/list.html", {
        "request": request,
        "repo_data": repo_data,
    })


@router.post("/add")
def add_repo(
    request: Request,
    full_name: str = Form(...),
    session: Session = Depends(get_session),
):
    """Add a new repository by full_name (owner/repo)."""
    existing = session.exec(
        select(Repository).where(Repository.full_name == full_name)
    ).first()
    if existing:
        return RedirectResponse(url="/repos", status_code=303)

    settings = get_settings()
    if not settings.github_token:
        return RedirectResponse(url="/settings?error=no_token", status_code=303)

    client = GitHubClient()
    owner, repo_name = full_name.split("/", 1)
    gh_repo = client.get_repo(owner, repo_name)

    repo = Repository(
        github_id=gh_repo["id"],
        owner=owner,
        name=repo_name,
        full_name=gh_repo["full_name"],
        description=gh_repo.get("description"),
        default_branch=gh_repo.get("default_branch", "main"),
    )
    session.add(repo)
    session.commit()
    return RedirectResponse(url="/repos", status_code=303)


@router.get("/{repo_id}", response_class=HTMLResponse)
def repo_detail(
    request: Request,
    repo_id: int,
    reviewer: str = "",
    file_path: str = "",
    has_candidate: str = "",
    page: int = 1,
    session: Session = Depends(get_session),
):
    repo = session.get(Repository, repo_id)
    if not repo:
        return HTMLResponse("Not found", status_code=404)

    query = select(ReviewRecord).where(ReviewRecord.repo_id == repo_id)
    if reviewer:
        query = query.where(ReviewRecord.reviewer_login == reviewer)
    if file_path:
        query = query.where(ReviewRecord.file_path.contains(file_path))
    query = query.order_by(ReviewRecord.github_created_at.desc())

    all_records = session.exec(query).all()
    page_size = 30
    total = len(all_records)
    records = all_records[(page - 1) * page_size: page * page_size]

    cp = session.exec(
        select(SyncCheckpoint).where(SyncCheckpoint.repo_id == repo_id)
    ).first()

    # Distinct reviewers for filter dropdown
    reviewers = sorted({r.reviewer_login for r in session.exec(
        select(ReviewRecord).where(ReviewRecord.repo_id == repo_id)
    ).all()})

    return templates.TemplateResponse("repos/detail.html", {
        "request": request,
        "repo": repo,
        "records": records,
        "checkpoint": cp,
        "reviewers": reviewers,
        "selected_reviewer": reviewer,
        "selected_file": file_path,
        "page": page,
        "total": total,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    })


@router.post("/{repo_id}/bootstrap")
def trigger_bootstrap(repo_id: int):
    enqueue_job("bootstrap", {"repo_id": repo_id})
    return RedirectResponse(url=f"/jobs", status_code=303)


@router.post("/{repo_id}/sync")
def trigger_sync(repo_id: int):
    enqueue_job("incremental_sync", {"repo_id": repo_id})
    return RedirectResponse(url=f"/jobs", status_code=303)


@router.post("/{repo_id}/relearn")
def trigger_relearn(repo_id: int):
    enqueue_job("relearn", {"repo_id": repo_id})
    return RedirectResponse(url=f"/jobs", status_code=303)
