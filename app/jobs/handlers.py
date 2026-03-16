"""Job handlers — one function per job_type.

Each handler receives a `scope` dict and returns (summary_str, error_str | None).
"""
import logging
from typing import Tuple, Optional

logger = logging.getLogger(__name__)


def dispatch(job_type: str, scope: dict) -> Tuple[str, Optional[str]]:
    handlers = {
        "bootstrap": handle_bootstrap,
        "incremental_sync": handle_incremental_sync,
        "relearn": handle_relearn,
        "export": handle_export,
    }
    handler = handlers.get(job_type)
    if handler is None:
        return "", f"Unknown job type: {job_type}"
    try:
        return handler(scope)
    except Exception as exc:
        logger.exception("Handler %s raised: %s", job_type, exc)
        return "", str(exc)


def handle_bootstrap(scope: dict) -> Tuple[str, Optional[str]]:
    """Full historical sync for one or more repos."""
    from app.services.sync_service import bootstrap_repo

    repo_id = scope.get("repo_id")
    if not repo_id:
        return "", "scope.repo_id is required for bootstrap"

    counts = bootstrap_repo(repo_id)
    summary = (
        f"Bootstrap complete: {counts['prs']} PRs, "
        f"{counts['reviews']} reviews, "
        f"{counts['comments']} comments, "
        f"{counts['records']} review records"
    )
    return summary, None


def handle_incremental_sync(scope: dict) -> Tuple[str, Optional[str]]:
    from app.services.sync_service import incremental_sync_repo

    repo_id = scope.get("repo_id")
    if not repo_id:
        return "", "scope.repo_id is required for incremental_sync"

    counts = incremental_sync_repo(repo_id)
    summary = (
        f"Incremental sync: {counts['changed_prs']} PRs updated, "
        f"{counts['new_records']} new review records"
    )
    return summary, None


def handle_relearn(scope: dict) -> Tuple[str, Optional[str]]:
    from app.services.learning_service import run_relearn

    repo_id = scope.get("repo_id")  # None means all repos
    counts = run_relearn(repo_id)
    summary = f"Relearn complete: {counts['candidates']} candidates generated/updated"
    return summary, None


def handle_export(scope: dict) -> Tuple[str, Optional[str]]:
    from app.services.export_service import export_skill_drafts

    repo_id = scope.get("repo_id")
    user_instructions = scope.get("user_instructions", "")
    include_drafts = bool(scope.get("include_drafts", False))

    paths = export_skill_drafts(repo_id, user_instructions, include_drafts)
    summary = f"Exported {len(paths)} skill draft(s): {', '.join(str(p) for p in paths)}"
    return summary, None
