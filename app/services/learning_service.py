"""Learning service: generates NormCandidate entries from ReviewRecords via LLM."""
import json
import logging
from datetime import datetime
from typing import Optional

import httpx
from sqlmodel import Session, select

from app.config import get_settings
from app.database import get_engine
from app.models.repository import Repository
from app.models.review_record import ReviewRecord
from app.models.norm_candidate import NormCandidate, CandidateEvidence
from app.models.sync_job import SyncCheckpoint

logger = logging.getLogger(__name__)

BATCH_SIZE = 60   # records to include per LLM call
MAX_BODY_LEN = 300


def _truncate(text: str, n: int = MAX_BODY_LEN) -> str:
    return text if len(text) <= n else text[:n] + "…"


def _build_records_text(records: list[ReviewRecord]) -> str:
    lines = []
    for i, r in enumerate(records, 1):
        loc = f" [{r.file_path}:{r.line_start}]" if r.file_path else ""
        lines.append(
            f"{i}. [{r.reviewer_login}]{loc} PR#{r.pr_number} ({r.review_state or '-'}): "
            f"{_truncate(r.comment_body)}"
        )
    return "\n".join(lines)


SYSTEM_PROMPT = """\
You are a senior engineering lead analyzing GitHub code review comments for a team.
Your job: extract stable, actionable team coding norms from the review records provided.

Rules:
- Each norm must be directly supported by multiple review comments (evidence).
- Focus on patterns that appear at least twice, not one-off personal opinions.
- Distinguish: core norms (universal, repo-agnostic) vs repo-specific norms.
- Be concrete and specific — avoid vague generalities.
- Output ONLY valid JSON, no prose outside the JSON.

Output format (JSON array):
[
  {
    "title": "short imperative title",
    "statement": "clear one- or two-sentence rule",
    "rationale": "why this matters to the team",
    "scope_type": "core" | "repo",
    "applies_to": "e.g. Go, Python, API design, testing (optional)",
    "evidence_indices": [1, 5, 12]  // 1-based indices from the input list
  }
]
If no stable patterns found, return an empty array: []
"""


def _call_llm(records_text: str, repo_name: str) -> list[dict]:
    settings = get_settings()
    if not settings.llm_api_key:
        raise ValueError("LLM_API_KEY is not set")

    url = settings.llm_base_url.rstrip("/") + "/chat/completions"
    user_msg = f"Repo: {repo_name}\n\nReview records:\n{records_text}"

    resp = httpx.post(
        url,
        headers={
            "Authorization": f"{settings.llm_api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": settings.llm_model,
            "max_tokens": 4096,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
        },
        timeout=120,
    )
    resp.raise_for_status()
    text = resp.json()["choices"][0]["message"]["content"].strip()

    # Strip markdown code fences if present
    if text.startswith("```"):
        text = text.split("```", 2)[1]
        if text.startswith("json"):
            text = text[4:]
        text = text.rsplit("```", 1)[0].strip()
    return json.loads(text)


def run_relearn(repo_id: Optional[int]) -> dict:
    """Generate/update NormCandidates for one repo (or all repos if repo_id is None)."""
    engine = get_engine()
    counts = {"candidates": 0}

    with Session(engine) as session:
        if repo_id:
            repos = [session.get(Repository, repo_id)]
            repos = [r for r in repos if r is not None]
        else:
            repos = session.exec(select(Repository).where(Repository.is_active == True)).all()

        for repo_db in repos:
            try:
                n = _relearn_repo(session, repo_db)
                counts["candidates"] += n
            except Exception as exc:
                logger.error("Relearn failed for %s: %s", repo_db.full_name, exc)

    return counts


def _relearn_repo(session: Session, repo_db: Repository) -> int:
    logger.info("Relearn: %s", repo_db.full_name)

    records = session.exec(
        select(ReviewRecord)
        .where(ReviewRecord.repo_id == repo_db.id)
        .order_by(ReviewRecord.github_created_at)
    ).all()

    if not records:
        logger.info("No records for %s, skipping", repo_db.full_name)
        return 0

    all_candidates_data: list[tuple[dict, list[ReviewRecord]]] = []

    # Process in batches to stay within token limits
    for batch_start in range(0, len(records), BATCH_SIZE):
        batch = records[batch_start: batch_start + BATCH_SIZE]
        records_text = _build_records_text(batch)
        try:
            candidates_json = _call_llm(records_text, repo_db.full_name)
        except Exception as exc:
            logger.error("LLM call failed for %s batch %d: %s", repo_db.full_name, batch_start, exc)
            continue

        for c in candidates_json:
            evidence_records = [batch[i - 1] for i in c.get("evidence_indices", []) if 0 < i <= len(batch)]
            all_candidates_data.append((c, evidence_records))

    # Persist candidates
    created = 0
    for c_data, evidence_records in all_candidates_data:
        # Avoid exact duplicate titles within this repo
        existing = session.exec(
            select(NormCandidate)
            .where(NormCandidate.repo_id == repo_db.id)
            .where(NormCandidate.title == c_data["title"])
        ).first()

        if existing and existing.status != "rejected":
            # Update evidence count and move on
            existing.evidence_count = len(evidence_records)
            existing.updated_at = datetime.utcnow()
            session.add(existing)
            _upsert_evidences(session, existing, evidence_records)
            continue

        # Build reviewer summary
        reviewers = list({r.reviewer_login for r in evidence_records})
        reviewer_summary = ", ".join(reviewers[:5])

        candidate = NormCandidate(
            repo_id=repo_db.id if c_data.get("scope_type") == "repo" else None,
            title=c_data["title"],
            statement=c_data["statement"],
            rationale=c_data.get("rationale"),
            scope_type=c_data.get("scope_type", "core"),
            applies_to=c_data.get("applies_to"),
            status="draft",
            evidence_count=len(evidence_records),
            primary_reviewer_summary=reviewer_summary,
        )
        session.add(candidate)
        session.flush()
        _upsert_evidences(session, candidate, evidence_records)
        created += 1

    session.commit()

    # Update learn timestamp
    cp = session.exec(
        select(SyncCheckpoint).where(SyncCheckpoint.repo_id == repo_db.id)
    ).first()
    if cp:
        cp.last_learn_at = datetime.utcnow()
        session.add(cp)
        session.commit()

    logger.info("Relearn %s: %d new candidates", repo_db.full_name, created)
    return created


def _upsert_evidences(session: Session, candidate: NormCandidate, records: list[ReviewRecord]):
    existing_record_ids = {
        e.review_record_id
        for e in session.exec(
            select(CandidateEvidence).where(CandidateEvidence.candidate_id == candidate.id)
        ).all()
    }
    for r in records:
        if r.id not in existing_record_ids:
            session.add(CandidateEvidence(
                candidate_id=candidate.id,
                review_record_id=r.id,
            ))
