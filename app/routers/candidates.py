from fastapi import APIRouter, Request, Depends, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from app.templates_config import templates
from pathlib import Path
from datetime import datetime
from sqlmodel import Session, select

from app.database import get_session
from app.models.norm_candidate import NormCandidate, CandidateEvidence
from app.models.review_record import ReviewRecord
from app.models.repository import Repository

router = APIRouter(prefix="/candidates", tags=["candidates"])


@router.get("", response_class=HTMLResponse)
def candidate_list(
    request: Request,
    repo_id: int = 0,
    status: str = "",
    scope_type: str = "",
    page: int = 1,
    session: Session = Depends(get_session),
):
    query = select(NormCandidate)
    if repo_id:
        query = query.where(NormCandidate.repo_id == repo_id)
    if status:
        query = query.where(NormCandidate.status == status)
    if scope_type:
        query = query.where(NormCandidate.scope_type == scope_type)
    query = query.order_by(NormCandidate.created_at.desc())

    all_candidates = session.exec(query).all()
    page_size = 30
    total = len(all_candidates)
    candidates = all_candidates[(page - 1) * page_size: page * page_size]

    repos = session.exec(select(Repository)).all()

    return templates.TemplateResponse("candidates/list.html", {
        "request": request,
        "candidates": candidates,
        "repos": repos,
        "selected_repo_id": repo_id,
        "selected_status": status,
        "selected_scope": scope_type,
        "page": page,
        "total": total,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    })


@router.get("/{candidate_id}", response_class=HTMLResponse)
def candidate_detail(
    request: Request,
    candidate_id: int,
    session: Session = Depends(get_session),
):
    candidate = session.get(NormCandidate, candidate_id)
    if not candidate:
        return HTMLResponse("Not found", status_code=404)

    repo = session.get(Repository, candidate.repo_id) if candidate.repo_id else None

    evidences = session.exec(
        select(CandidateEvidence).where(CandidateEvidence.candidate_id == candidate_id)
    ).all()
    evidence_records = []
    for e in evidences:
        r = session.get(ReviewRecord, e.review_record_id)
        if r:
            evidence_records.append(r)

    return templates.TemplateResponse("candidates/detail.html", {
        "request": request,
        "candidate": candidate,
        "repo": repo,
        "evidence_records": evidence_records,
    })


@router.post("/{candidate_id}/action")
def candidate_action(
    candidate_id: int,
    action: str = Form(...),
    session: Session = Depends(get_session),
):
    """accept_core | accept_repo | reject"""
    candidate = session.get(NormCandidate, candidate_id)
    if not candidate:
        return HTMLResponse("Not found", status_code=404)

    if action == "accept_core":
        candidate.status = "accepted"
        candidate.scope_type = "core"
        candidate.repo_id = None
    elif action == "accept_repo":
        candidate.status = "accepted"
        candidate.scope_type = "repo"
    elif action == "reject":
        candidate.status = "rejected"

    candidate.updated_at = datetime.utcnow()
    session.add(candidate)
    session.commit()
    return RedirectResponse(url=f"/candidates/{candidate_id}", status_code=303)
