"""GitHub REST API client with pagination, rate-limit handling and retry."""
import logging
import time
from datetime import datetime
from typing import Any, Generator, Optional

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)

BASE_URL = "https://api.github.com"


class GitHubClient:
    def __init__(self, token: Optional[str] = None):
        settings = get_settings()
        token = token or settings.github_token
        if not token:
            raise ValueError("GITHUB_TOKEN is not set")
        self._headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def _get(self, path: str, params: Optional[dict] = None) -> Any:
        url = f"{BASE_URL}{path}"
        for attempt in range(6):
            try:
                resp = httpx.get(url, headers=self._headers, params=params, timeout=45)
                # 429 = explicit rate limit; 403 with Retry-After = secondary rate limit
                # 403 without Retry-After = permission denied — don't retry
                if resp.status_code == 429 or (
                    resp.status_code == 403 and "Retry-After" in resp.headers
                ):
                    retry_after = int(resp.headers.get("Retry-After", 60))
                    logger.warning("Rate limited. Waiting %ss …", retry_after)
                    time.sleep(retry_after)
                    continue
                resp.raise_for_status()
                return resp.json()
            except httpx.HTTPStatusError as exc:
                if attempt == 5:
                    raise
                wait = 2 ** attempt
                logger.warning("HTTP %s on %s, retry in %ss", exc.response.status_code, path, wait)
                time.sleep(wait)
            except (httpx.TransportError, httpx.TimeoutException, OSError) as exc:
                # Covers SSL EOF, connection reset, timeouts, etc.
                if attempt == 5:
                    raise
                wait = 3 * (attempt + 1)
                logger.warning("Network error on %s (%s), retry in %ss", path, type(exc).__name__, wait)
                time.sleep(wait)
        raise RuntimeError(f"Failed to GET {path} after 6 attempts")

    def paginate(self, path: str, params: Optional[dict] = None) -> Generator[Any, None, None]:
        """Yield items from all pages."""
        page = 1
        per_page = 100
        params = dict(params or {})
        params.update({"per_page": per_page, "page": page})

        while True:
            data = self._get(path, params)
            if not data:
                break
            yield from data
            if len(data) < per_page:
                break
            page += 1
            params["page"] = page

    # ── High-level methods ──────────────────────────────────────────────────

    def get_repo(self, owner: str, repo: str) -> dict:
        return self._get(f"/repos/{owner}/{repo}")

    def list_pull_requests(
        self,
        owner: str,
        repo: str,
        state: str = "all",
        since: Optional[datetime] = None,
        sort: str = "updated",
        direction: str = "desc",
    ) -> Generator[dict, None, None]:
        """List PRs, optionally stopping when updated_at < since (for incremental sync)."""
        params: dict = {"state": state, "sort": sort, "direction": direction}
        for pr in self.paginate(f"/repos/{owner}/{repo}/pulls", params):
            if since and direction == "desc":
                pr_updated = datetime.fromisoformat(
                    pr["updated_at"].replace("Z", "+00:00")
                ).replace(tzinfo=None)
                if pr_updated < since:
                    return
            yield pr

    def get_pull_request(self, owner: str, repo: str, number: int) -> dict:
        return self._get(f"/repos/{owner}/{repo}/pulls/{number}")

    def list_reviews(self, owner: str, repo: str, pr_number: int) -> Generator[dict, None, None]:
        yield from self.paginate(f"/repos/{owner}/{repo}/pulls/{pr_number}/reviews")

    def list_review_comments(
        self, owner: str, repo: str, pr_number: int
    ) -> Generator[dict, None, None]:
        yield from self.paginate(f"/repos/{owner}/{repo}/pulls/{pr_number}/comments")

    def list_issue_comments(
        self, owner: str, repo: str, pr_number: int
    ) -> Generator[dict, None, None]:
        yield from self.paginate(f"/repos/{owner}/{repo}/issues/{pr_number}/comments")

    def list_files(self, owner: str, repo: str, pr_number: int) -> Generator[dict, None, None]:
        yield from self.paginate(f"/repos/{owner}/{repo}/pulls/{pr_number}/files")

    def list_org_repos(self, org: str) -> Generator[dict, None, None]:
        yield from self.paginate(f"/orgs/{org}/repos", {"type": "all"})
