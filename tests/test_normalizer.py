"""Tests for app/services/normalizer.py — build_review_records_for_pr.

Uses an in-memory SQLite database so no real DB file is touched.
No network calls are made; GitHubClient is never imported or used here.
"""
import pytest
from datetime import datetime
from sqlmodel import SQLModel, Session, create_engine, select

# Import all models so SQLModel registers their metadata before create_all
from app.models.repository import Repository
from app.models.pull_request import PullRequest
from app.models.review import Review, ReviewComment, IssueComment
from app.models.review_record import ReviewRecord, ReviewerProfile
from app.models.norm_candidate import NormCandidate, CandidateEvidence
from app.models.skill_draft import SkillDraft
from app.models.sync_job import SyncJob, SyncCheckpoint

from app.services.normalizer import build_review_records_for_pr


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(name="engine")
def engine_fixture():
    """Fresh in-memory SQLite engine per test."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    SQLModel.metadata.create_all(engine)
    yield engine
    SQLModel.metadata.drop_all(engine)


@pytest.fixture(name="session")
def session_fixture(engine):
    with Session(engine) as session:
        yield session


@pytest.fixture(name="repo")
def repo_fixture(session):
    repo = Repository(
        github_id=1001,
        owner="acme",
        name="backend",
        full_name="acme/backend",
    )
    session.add(repo)
    session.flush()
    return repo


@pytest.fixture(name="pr")
def pr_fixture(session, repo):
    pr = PullRequest(
        github_id=2001,
        repo_id=repo.id,
        number=42,
        title="Add feature X",
        author_login="alice",
        state="closed",
        base_branch="main",
        head_branch="feature/x",
        html_url="https://github.com/acme/backend/pull/42",
        github_created_at=datetime(2024, 1, 1),
        github_updated_at=datetime(2024, 1, 2),
    )
    session.add(pr)
    session.flush()
    return pr


def _now():
    return datetime(2024, 1, 5)


# ── Helper: count ReviewRecords in session ────────────────────────────────────

def _count_records(session, pr_id):
    return len(session.exec(select(ReviewRecord).where(ReviewRecord.pull_request_id == pr_id)).all())


def _all_records(session, pr_id):
    return session.exec(select(ReviewRecord).where(ReviewRecord.pull_request_id == pr_id)).all()


# ── Tests ─────────────────────────────────────────────────────────────────────

class TestReviewCommentNormalization:
    """Review comments should produce review_record rows."""

    def test_review_comment_creates_record(self, session, repo, pr):
        """A valid review_comment with sufficient length is normalized correctly."""
        rc = ReviewComment(
            github_id=3001,
            pull_request_id=pr.id,
            reviewer_login="bob",
            body="Please use a more descriptive variable name here.",
            path="src/main.py",
            line=10,
            html_url="https://github.com/acme/backend/pull/42#r3001",
            github_created_at=_now(),
            github_updated_at=_now(),
        )
        session.add(rc)
        session.flush()

        count = build_review_records_for_pr(session, repo, pr)

        assert count == 1
        records = _all_records(session, pr.id)
        assert len(records) == 1
        rec = records[0]
        assert rec.source_type == "review_comment"
        assert rec.source_id == 3001
        assert rec.reviewer_login == "bob"
        assert rec.pr_number == 42
        assert rec.file_path == "src/main.py"
        assert rec.comment_body == rc.body

    def test_review_comment_carries_review_state(self, session, repo, pr):
        """review_state is pulled from the parent Review row via review_github_id."""
        rv = Review(
            github_id=5001,
            pull_request_id=pr.id,
            reviewer_login="bob",
            state="CHANGES_REQUESTED",
            body="",
            html_url="https://github.com/acme/backend/pull/42#r5001",
        )
        session.add(rv)
        session.flush()

        rc = ReviewComment(
            github_id=3002,
            pull_request_id=pr.id,
            review_github_id=5001,
            reviewer_login="bob",
            body="Please use a more descriptive variable name here.",
            path="src/main.py",
            line=10,
            html_url="https://github.com/acme/backend/pull/42#r3002",
            github_created_at=_now(),
            github_updated_at=_now(),
        )
        session.add(rc)
        session.flush()

        build_review_records_for_pr(session, repo, pr)
        records = _all_records(session, pr.id)
        # The single review_comment record
        rc_records = [r for r in records if r.source_type == "review_comment"]
        assert len(rc_records) == 1
        assert rc_records[0].review_state == "CHANGES_REQUESTED"

    def test_review_comment_line_start_takes_precedence(self, session, repo, pr):
        """line_start populates line_start; line populates line_end."""
        rc = ReviewComment(
            github_id=3010,
            pull_request_id=pr.id,
            reviewer_login="carol",
            body="Extract this block into its own function for clarity.",
            path="src/utils.py",
            line=20,
            start_line=15,
            html_url="https://github.com/acme/backend/pull/42#r3010",
            github_created_at=_now(),
            github_updated_at=_now(),
        )
        session.add(rc)
        session.flush()

        build_review_records_for_pr(session, repo, pr)
        records = _all_records(session, pr.id)
        assert records[0].line_start == 15
        assert records[0].line_end == 20


class TestBotFiltering:
    """Comments from bot accounts must be skipped."""

    def test_bot_review_comment_is_filtered(self, session, repo, pr):
        rc = ReviewComment(
            github_id=3100,
            pull_request_id=pr.id,
            reviewer_login="dependabot[bot]",
            body="Bumping dependency version to resolve vulnerability.",
            path="requirements.txt",
            line=5,
            html_url="https://github.com/acme/backend/pull/42#r3100",
            github_created_at=_now(),
            github_updated_at=_now(),
        )
        session.add(rc)
        session.flush()

        count = build_review_records_for_pr(session, repo, pr)
        assert count == 0
        assert _count_records(session, pr.id) == 0

    def test_bot_issue_comment_is_filtered(self, session, repo, pr):
        ic = IssueComment(
            github_id=4100,
            pull_request_id=pr.id,
            author_login="stale[bot]",
            body="This PR has been marked as stale because it has no activity.",
            html_url="https://github.com/acme/backend/pull/42#issuecomment-4100",
            github_created_at=_now(),
            github_updated_at=_now(),
        )
        session.add(ic)
        session.flush()

        count = build_review_records_for_pr(session, repo, pr)
        assert count == 0


class TestShortCommentFiltering:
    """Comments shorter than MIN_BODY_LEN (10 chars) must be dropped."""

    def test_short_review_comment_filtered(self, session, repo, pr):
        rc = ReviewComment(
            github_id=3200,
            pull_request_id=pr.id,
            reviewer_login="bob",
            body="+1",          # 2 chars — too short
            path="src/x.py",
            line=1,
            html_url="https://github.com/acme/backend/pull/42#r3200",
            github_created_at=_now(),
            github_updated_at=_now(),
        )
        session.add(rc)
        session.flush()

        count = build_review_records_for_pr(session, repo, pr)
        assert count == 0

    def test_short_issue_comment_filtered(self, session, repo, pr):
        ic = IssueComment(
            github_id=4200,
            pull_request_id=pr.id,
            author_login="carol",
            body="LGTM",        # 4 chars — too short
            html_url="https://github.com/acme/backend/pull/42#issuecomment-4200",
            github_created_at=_now(),
            github_updated_at=_now(),
        )
        session.add(ic)
        session.flush()

        count = build_review_records_for_pr(session, repo, pr)
        assert count == 0

    def test_exactly_min_len_is_kept(self, session, repo, pr):
        """Body of exactly 10 chars should NOT be filtered (< 10 is the condition)."""
        rc = ReviewComment(
            github_id=3201,
            pull_request_id=pr.id,
            reviewer_login="dave",
            body="1234567890",   # exactly 10 chars
            path="src/y.py",
            line=5,
            html_url="https://github.com/acme/backend/pull/42#r3201",
            github_created_at=_now(),
            github_updated_at=_now(),
        )
        session.add(rc)
        session.flush()

        count = build_review_records_for_pr(session, repo, pr)
        assert count == 1


class TestIssueCommentPRAuthorFilter:
    """Issue comments from the PR author should be excluded."""

    def test_pr_author_issue_comment_excluded(self, session, repo, pr):
        """PR author is 'alice'. Her own issue comment must be skipped."""
        ic = IssueComment(
            github_id=4300,
            pull_request_id=pr.id,
            author_login="alice",          # same as pr.author_login
            body="I'll address this in the next commit, thanks!",
            html_url="https://github.com/acme/backend/pull/42#issuecomment-4300",
            github_created_at=_now(),
            github_updated_at=_now(),
        )
        session.add(ic)
        session.flush()

        count = build_review_records_for_pr(session, repo, pr)
        assert count == 0

    def test_non_author_issue_comment_included(self, session, repo, pr):
        """Issue comment from a reviewer (not the PR author) should be included."""
        ic = IssueComment(
            github_id=4301,
            pull_request_id=pr.id,
            author_login="bob",            # different from 'alice'
            body="Please add unit tests before merging this change.",
            html_url="https://github.com/acme/backend/pull/42#issuecomment-4301",
            github_created_at=_now(),
            github_updated_at=_now(),
        )
        session.add(ic)
        session.flush()

        count = build_review_records_for_pr(session, repo, pr)
        assert count == 1
        records = _all_records(session, pr.id)
        assert records[0].source_type == "issue_comment"
        assert records[0].reviewer_login == "bob"


class TestReviewBodyNormalization:
    """Non-empty review body from non-author, non-bot reviewers should be kept."""

    def test_review_body_creates_record(self, session, repo, pr):
        rv = Review(
            github_id=5100,
            pull_request_id=pr.id,
            reviewer_login="carol",
            state="APPROVED",
            body="Overall looks good, but please address the naming issues mentioned inline.",
            html_url="https://github.com/acme/backend/pull/42#pullrequestreview-5100",
            github_submitted_at=_now(),
        )
        session.add(rv)
        session.flush()

        count = build_review_records_for_pr(session, repo, pr)
        assert count == 1
        records = _all_records(session, pr.id)
        assert records[0].source_type == "review_body"
        assert records[0].reviewer_login == "carol"
        assert records[0].review_state == "APPROVED"

    def test_review_body_from_pr_author_excluded(self, session, repo, pr):
        """Review where reviewer == PR author should be skipped."""
        rv = Review(
            github_id=5101,
            pull_request_id=pr.id,
            reviewer_login="alice",        # same as pr.author_login
            state="COMMENTED",
            body="Self-review: this implementation satisfies the requirements.",
            html_url="https://github.com/acme/backend/pull/42#pullrequestreview-5101",
            github_submitted_at=_now(),
        )
        session.add(rv)
        session.flush()

        count = build_review_records_for_pr(session, repo, pr)
        assert count == 0

    def test_review_body_from_bot_excluded(self, session, repo, pr):
        rv = Review(
            github_id=5102,
            pull_request_id=pr.id,
            reviewer_login="codecov[bot]",
            state="COMMENTED",
            body="Coverage decreased by 3%25 after this change.",
            html_url="https://github.com/acme/backend/pull/42#pullrequestreview-5102",
            github_submitted_at=_now(),
        )
        session.add(rv)
        session.flush()

        count = build_review_records_for_pr(session, repo, pr)
        assert count == 0

    def test_short_review_body_excluded(self, session, repo, pr):
        rv = Review(
            github_id=5103,
            pull_request_id=pr.id,
            reviewer_login="dave",
            state="APPROVED",
            body="OK",           # too short
            html_url="https://github.com/acme/backend/pull/42#pullrequestreview-5103",
            github_submitted_at=_now(),
        )
        session.add(rv)
        session.flush()

        count = build_review_records_for_pr(session, repo, pr)
        assert count == 0

    def test_empty_review_body_excluded(self, session, repo, pr):
        rv = Review(
            github_id=5104,
            pull_request_id=pr.id,
            reviewer_login="eve",
            state="APPROVED",
            body="",
            html_url="https://github.com/acme/backend/pull/42#pullrequestreview-5104",
            github_submitted_at=_now(),
        )
        session.add(rv)
        session.flush()

        count = build_review_records_for_pr(session, repo, pr)
        assert count == 0


class TestIdempotency:
    """Calling build_review_records_for_pr twice should not duplicate records."""

    def test_second_call_replaces_first(self, session, repo, pr):
        rc = ReviewComment(
            github_id=3300,
            pull_request_id=pr.id,
            reviewer_login="bob",
            body="Extract this into a helper function to reduce duplication.",
            path="src/main.py",
            line=30,
            html_url="https://github.com/acme/backend/pull/42#r3300",
            github_created_at=_now(),
            github_updated_at=_now(),
        )
        session.add(rc)
        session.flush()

        count1 = build_review_records_for_pr(session, repo, pr)
        session.flush()
        count2 = build_review_records_for_pr(session, repo, pr)
        session.flush()

        assert count1 == 1
        assert count2 == 1
        # After two runs there should still be only 1 record (delete+recreate)
        assert _count_records(session, pr.id) == 1


class TestMixedSources:
    """Multiple source types for one PR produce the expected total count."""

    def test_all_three_sources(self, session, repo, pr):
        # 1. review_comment (valid)
        rc = ReviewComment(
            github_id=9001,
            pull_request_id=pr.id,
            reviewer_login="bob",
            body="Use a constant here instead of a magic number.",
            path="src/calc.py",
            line=8,
            html_url="https://github.com/acme/backend/pull/42#r9001",
            github_created_at=_now(),
            github_updated_at=_now(),
        )

        # 2. issue_comment from reviewer (valid)
        ic = IssueComment(
            github_id=9002,
            pull_request_id=pr.id,
            author_login="carol",
            body="Please update the API documentation for this endpoint.",
            html_url="https://github.com/acme/backend/pull/42#issuecomment-9002",
            github_created_at=_now(),
            github_updated_at=_now(),
        )

        # 3. review body (valid)
        rv = Review(
            github_id=9003,
            pull_request_id=pr.id,
            reviewer_login="dave",
            state="CHANGES_REQUESTED",
            body="The error handling strategy needs to be consistent across the module.",
            html_url="https://github.com/acme/backend/pull/42#pullrequestreview-9003",
            github_submitted_at=_now(),
        )

        # 4. bot review_comment (should be filtered)
        rc_bot = ReviewComment(
            github_id=9004,
            pull_request_id=pr.id,
            reviewer_login="lgtm-com[bot]",
            body="Found 2 new issues in this pull request.",
            path="src/calc.py",
            line=10,
            html_url="https://github.com/acme/backend/pull/42#r9004",
            github_created_at=_now(),
            github_updated_at=_now(),
        )

        # 5. short issue comment (should be filtered)
        ic_short = IssueComment(
            github_id=9005,
            pull_request_id=pr.id,
            author_login="eve",
            body="nit",
            html_url="https://github.com/acme/backend/pull/42#issuecomment-9005",
            github_created_at=_now(),
            github_updated_at=_now(),
        )

        for obj in (rc, ic, rv, rc_bot, ic_short):
            session.add(obj)
        session.flush()

        count = build_review_records_for_pr(session, repo, pr)

        # Only 3 valid sources, 2 filtered
        assert count == 3
        records = _all_records(session, pr.id)
        source_types = {r.source_type for r in records}
        assert source_types == {"review_comment", "issue_comment", "review_body"}
