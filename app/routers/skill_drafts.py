from fastapi import APIRouter, Request, Depends, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from app.templates_config import templates
from sqlmodel import Session, select, func

from app.database import get_session
from app.models.skill_draft import SkillDraft
from app.models.repository import Repository
from app.models.norm_candidate import NormCandidate
from app.jobs.runner import enqueue_job

router = APIRouter(prefix="/skill-drafts", tags=["skill_drafts"])


@router.get("", response_class=HTMLResponse)
def skill_draft_list(request: Request, session: Session = Depends(get_session)):
    drafts = session.exec(
        select(SkillDraft).order_by(SkillDraft.generated_at.desc())
    ).all()
    repos = session.exec(select(Repository)).all()

    # Candidate stats for the form
    total = session.exec(select(func.count()).select_from(NormCandidate)).one()
    accepted = session.exec(
        select(func.count()).select_from(NormCandidate)
        .where(NormCandidate.status == "accepted")
    ).one()
    draft_count = session.exec(
        select(func.count()).select_from(NormCandidate)
        .where(NormCandidate.status == "draft")
    ).one()

    return templates.TemplateResponse("skill_drafts/list.html", {
        "request": request,
        "drafts": drafts,
        "repos": repos,
        "stats": {"total": total, "accepted": accepted, "draft": draft_count},
    })


@router.get("/{draft_id}", response_class=HTMLResponse)
def skill_draft_detail(request: Request, draft_id: int, session: Session = Depends(get_session)):
    draft = session.get(SkillDraft, draft_id)
    if not draft:
        return HTMLResponse("Not found", status_code=404)
    return templates.TemplateResponse("skill_drafts/detail.html", {
        "request": request,
        "draft": draft,
    })


@router.post("/export")
def trigger_export(
    repo_id: int = Form(0),
    user_instructions: str = Form(""),
    include_drafts: bool = Form(False),
):
    scope: dict = {}
    if repo_id:
        scope["repo_id"] = repo_id
    if user_instructions.strip():
        scope["user_instructions"] = user_instructions.strip()
    if include_drafts:
        scope["include_drafts"] = True
    enqueue_job("export", scope)
    return RedirectResponse(url="/jobs", status_code=303)
