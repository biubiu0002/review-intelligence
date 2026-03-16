from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse
from app.templates_config import templates
from pathlib import Path
from sqlmodel import Session, select

from app.database import get_session
from app.models.review_record import ReviewRecord
from app.models.norm_candidate import NormCandidate, CandidateEvidence
from app.models.repository import Repository

router = APIRouter(prefix="/records", tags=["records"])


@router.get("/{record_id}", response_class=HTMLResponse)
def record_detail(request: Request, record_id: int, session: Session = Depends(get_session)):
    record = session.get(ReviewRecord, record_id)
    if not record:
        return HTMLResponse("Not found", status_code=404)

    repo = session.get(Repository, record.repo_id)

    evidences = session.exec(
        select(CandidateEvidence).where(CandidateEvidence.review_record_id == record_id)
    ).all()
    candidate_ids = [e.candidate_id for e in evidences]
    candidates = []
    for cid in candidate_ids:
        c = session.get(NormCandidate, cid)
        if c:
            candidates.append(c)

    return templates.TemplateResponse("records/detail.html", {
        "request": request,
        "record": record,
        "repo": repo,
        "candidates": candidates,
    })
