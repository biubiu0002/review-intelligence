"""Normalizer: converts raw GitHub data into ReviewRecord entities."""
import logging
from datetime import datetime
from typing import Optional

from sqlmodel import Session, select, delete

from app.models.pull_request import PullRequest
from app.models.repository import Repository
from app.models.review import Review, ReviewComment, IssueComment
from app.models.review_record import ReviewRecord

logger = logging.getLogger(__name__)

# Minimum comment length to qualify as a review record (ignore "+1", "LGTM", etc.)
MIN_BODY_LEN = 10

# reviewer login suffixes that are bots — skip them
BOT_SUFFIXES = ("[bot]",)


def _is_bot(login: str) -> bool:
    return any(login.endswith(s) for s in BOT_SUFFIXES)


def _truncate(text: str, max_len: int = 500) -> str:
    return text if len(text) <= max_len else text[:max_len] + "…"


def build_review_records_for_pr(
    session: Session, repo_db: Repository, pr_db: PullRequest
) -> int:
    """(Re)build ReviewRecord rows for one PR.

    Deletes existing records for this PR first, then recreates them from the
    current review_comments, issue_comments and review_body rows.

    Returns the number of records created.
    """
    # Remove stale records
    session.exec(
        delete(ReviewRecord).where(ReviewRecord.pull_request_id == pr_db.id)
    )
    session.flush()

    created = 0

    # 1. Inline review comments
    review_comments = session.exec(
        select(ReviewComment).where(ReviewComment.pull_request_id == pr_db.id)
    ).all()

    # Build a map: review_github_id -> state
    reviews = session.exec(
        select(Review).where(Review.pull_request_id == pr_db.id)
    ).all()
    review_state_map = {r.github_id: r.state for r in reviews}

    for rc in review_comments:
        if len(rc.body.strip()) < MIN_BODY_LEN:
            continue
        if _is_bot(rc.reviewer_login):
            continue
        state = review_state_map.get(rc.review_github_id) if rc.review_github_id else None
        record = ReviewRecord(
            repo_id=repo_db.id,
            pull_request_id=pr_db.id,
            source_type="review_comment",
            source_id=rc.github_id,
            reviewer_login=rc.reviewer_login,
            pr_number=pr_db.number,
            pr_title=pr_db.title,
            pr_author_login=pr_db.author_login,
            pr_html_url=pr_db.html_url,
            comment_body=rc.body,
            file_path=rc.path,
            line_start=rc.start_line or rc.line,
            line_end=rc.line,
            diff_hunk=_truncate(rc.diff_hunk or ""),
            review_state=state,
            github_created_at=rc.github_created_at,
            github_updated_at=rc.github_updated_at,
        )
        session.add(record)
        created += 1

    # 2. Review body comments (non-empty review body from reviewers, not authors)
    for rv in reviews:
        if not rv.body or len(rv.body.strip()) < MIN_BODY_LEN:
            continue
        if _is_bot(rv.reviewer_login):
            continue
        if rv.reviewer_login == pr_db.author_login:
            continue
        record = ReviewRecord(
            repo_id=repo_db.id,
            pull_request_id=pr_db.id,
            source_type="review_body",
            source_id=rv.github_id,
            reviewer_login=rv.reviewer_login,
            pr_number=pr_db.number,
            pr_title=pr_db.title,
            pr_author_login=pr_db.author_login,
            pr_html_url=pr_db.html_url,
            comment_body=rv.body,
            file_path=None,
            review_state=rv.state,
            github_created_at=rv.github_submitted_at or datetime.utcnow(),
            github_updated_at=rv.github_submitted_at or datetime.utcnow(),
        )
        session.add(record)
        created += 1

    # 3. Issue comments (PR-level discussion)
    issue_comments = session.exec(
        select(IssueComment).where(IssueComment.pull_request_id == pr_db.id)
    ).all()
    for ic in issue_comments:
        if len(ic.body.strip()) < MIN_BODY_LEN:
            continue
        if _is_bot(ic.author_login):
            continue
        # Only include comments from people who are NOT the PR author
        # (to focus on review feedback, not self-commentary)
        if ic.author_login == pr_db.author_login:
            continue
        record = ReviewRecord(
            repo_id=repo_db.id,
            pull_request_id=pr_db.id,
            source_type="issue_comment",
            source_id=ic.github_id,
            reviewer_login=ic.author_login,
            pr_number=pr_db.number,
            pr_title=pr_db.title,
            pr_author_login=pr_db.author_login,
            pr_html_url=pr_db.html_url,
            comment_body=ic.body,
            file_path=None,
            review_state=None,
            github_created_at=ic.github_created_at,
            github_updated_at=ic.github_updated_at,
        )
        session.add(record)
        created += 1

    session.flush()
    logger.debug("PR #%d → %d review records", pr_db.number, created)
    return created
