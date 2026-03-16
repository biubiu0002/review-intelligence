"""Sync service: bootstrap and incremental sync for GitHub review data."""
import logging
from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Session, select

from app.database import get_engine
from app.models.repository import Repository
from app.models.pull_request import PullRequest
from app.models.review import Review, ReviewComment, IssueComment, ChangedFile
from app.models.sync_job import SyncCheckpoint
from app.services.github_client import GitHubClient
from app.services.normalizer import build_review_records_for_pr

logger = logging.getLogger(__name__)


def _parse_dt(s: Optional[str]) -> Optional[datetime]:
    if not s:
        return None
    return datetime.fromisoformat(s.replace("Z", "+00:00")).replace(tzinfo=None)


def _upsert_pr(session: Session, repo_db: Repository, pr_data: dict) -> PullRequest:
    existing = session.exec(
        select(PullRequest).where(PullRequest.github_id == pr_data["id"])
    ).first()

    values = dict(
        github_id=pr_data["id"],
        repo_id=repo_db.id,
        number=pr_data["number"],
        title=pr_data["title"],
        body=pr_data.get("body") or "",
        author_login=pr_data["user"]["login"],
        state=pr_data["state"],
        base_branch=pr_data["base"]["ref"],
        head_branch=pr_data["head"]["ref"],
        html_url=pr_data["html_url"],
        merged_at=_parse_dt(pr_data.get("merged_at")),
        closed_at=_parse_dt(pr_data.get("closed_at")),
        github_created_at=_parse_dt(pr_data["created_at"]),
        github_updated_at=_parse_dt(pr_data["updated_at"]),
        updated_at=datetime.utcnow(),
    )
    if existing:
        for k, v in values.items():
            setattr(existing, k, v)
        session.add(existing)
        return existing
    pr = PullRequest(**values)
    session.add(pr)
    session.flush()
    return pr


def _sync_pr_details(
    session: Session,
    client: GitHubClient,
    owner: str,
    repo_name: str,
    pr_db: PullRequest,
    pr_number: int,
):
    """Fetch and upsert reviews, review_comments, issue_comments, changed_files for a PR."""
    # Reviews
    for rv in client.list_reviews(owner, repo_name, pr_number):
        existing = session.exec(
            select(Review).where(Review.github_id == rv["id"])
        ).first()
        vals = dict(
            github_id=rv["id"],
            pull_request_id=pr_db.id,
            reviewer_login=rv["user"]["login"],
            state=rv["state"],
            body=rv.get("body") or "",
            html_url=rv.get("html_url", ""),
            github_submitted_at=_parse_dt(rv.get("submitted_at")),
        )
        if existing:
            for k, v in vals.items():
                setattr(existing, k, v)
            session.add(existing)
        else:
            session.add(Review(**vals))

    # Review comments (inline)
    for rc in client.list_review_comments(owner, repo_name, pr_number):
        existing = session.exec(
            select(ReviewComment).where(ReviewComment.github_id == rc["id"])
        ).first()
        vals = dict(
            github_id=rc["id"],
            pull_request_id=pr_db.id,
            review_github_id=rc.get("pull_request_review_id"),
            reviewer_login=rc["user"]["login"],
            body=rc["body"],
            path=rc.get("path"),
            position=rc.get("position"),
            original_position=rc.get("original_position"),
            commit_id=rc.get("commit_id"),
            diff_hunk=rc.get("diff_hunk"),
            line=rc.get("line"),
            start_line=rc.get("start_line"),
            html_url=rc["html_url"],
            in_reply_to_id=rc.get("in_reply_to_id"),
            github_created_at=_parse_dt(rc["created_at"]),
            github_updated_at=_parse_dt(rc["updated_at"]),
        )
        if existing:
            for k, v in vals.items():
                setattr(existing, k, v)
            session.add(existing)
        else:
            session.add(ReviewComment(**vals))

    # Issue comments (PR-level comments)
    for ic in client.list_issue_comments(owner, repo_name, pr_number):
        existing = session.exec(
            select(IssueComment).where(IssueComment.github_id == ic["id"])
        ).first()
        vals = dict(
            github_id=ic["id"],
            pull_request_id=pr_db.id,
            author_login=ic["user"]["login"],
            body=ic["body"],
            html_url=ic["html_url"],
            github_created_at=_parse_dt(ic["created_at"]),
            github_updated_at=_parse_dt(ic["updated_at"]),
        )
        if existing:
            for k, v in vals.items():
                setattr(existing, k, v)
            session.add(existing)
        else:
            session.add(IssueComment(**vals))

    # Delete old changed_files and re-insert (simpler than upsert on filename)
    old_files = session.exec(
        select(ChangedFile).where(ChangedFile.pull_request_id == pr_db.id)
    ).all()
    for f in old_files:
        session.delete(f)
    session.flush()

    for cf in client.list_files(owner, repo_name, pr_number):
        session.add(ChangedFile(
            pull_request_id=pr_db.id,
            filename=cf["filename"],
            status=cf["status"],
            additions=cf.get("additions", 0),
            deletions=cf.get("deletions", 0),
            changes=cf.get("changes", 0),
            previous_filename=cf.get("previous_filename"),
        ))

    session.flush()


def bootstrap_repo(repo_id: int) -> dict:
    """Full historical sync for a repo. Returns counts dict."""
    engine = get_engine()
    client = GitHubClient()
    counts = {"prs": 0, "reviews": 0, "comments": 0, "records": 0}

    with Session(engine) as session:
        repo_db = session.get(Repository, repo_id)
        if not repo_db:
            raise ValueError(f"Repository {repo_id} not found")
        owner, repo_name = repo_db.full_name.split("/", 1)

        for pr_data in client.list_pull_requests(owner, repo_name, state="all"):
            pr_db = _upsert_pr(session, repo_db, pr_data)
            session.flush()
            _sync_pr_details(session, client, owner, repo_name, pr_db, pr_db.number)
            counts["prs"] += 1
            if counts["prs"] % 10 == 0:
                session.commit()
                logger.info("Bootstrap %s: %d PRs processed", repo_db.full_name, counts["prs"])

        session.commit()

        # Rebuild review_records for all PRs
        all_prs = session.exec(
            select(PullRequest).where(PullRequest.repo_id == repo_id)
        ).all()
        for pr_db in all_prs:
            n = build_review_records_for_pr(session, repo_db, pr_db)
            counts["records"] += n
        session.commit()

        # Update checkpoint
        cp = session.exec(
            select(SyncCheckpoint).where(SyncCheckpoint.repo_id == repo_id)
        ).first()
        if not cp:
            cp = SyncCheckpoint(repo_id=repo_id)
        cp.last_synced_at = datetime.utcnow()
        session.add(cp)
        session.commit()

    return counts


def incremental_sync_repo(repo_id: int) -> dict:
    """Sync only PRs updated since last sync watermark."""
    engine = get_engine()
    client = GitHubClient()
    counts = {"changed_prs": 0, "new_records": 0}

    with Session(engine) as session:
        repo_db = session.get(Repository, repo_id)
        if not repo_db:
            raise ValueError(f"Repository {repo_id} not found")
        owner, repo_name = repo_db.full_name.split("/", 1)

        cp = session.exec(
            select(SyncCheckpoint).where(SyncCheckpoint.repo_id == repo_id)
        ).first()
        since = cp.last_pr_updated_at if cp else None

        for pr_data in client.list_pull_requests(owner, repo_name, state="all", since=since):
            pr_db = _upsert_pr(session, repo_db, pr_data)
            session.flush()
            _sync_pr_details(session, client, owner, repo_name, pr_db, pr_db.number)
            n = build_review_records_for_pr(session, repo_db, pr_db)
            counts["new_records"] += n
            counts["changed_prs"] += 1

        session.commit()

        if not cp:
            cp = SyncCheckpoint(repo_id=repo_id)
        cp.last_synced_at = datetime.utcnow()
        cp.last_pr_updated_at = datetime.utcnow()
        session.add(cp)
        session.commit()

    return counts
