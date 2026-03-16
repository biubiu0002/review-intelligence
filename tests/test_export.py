"""Tests for app/services/export_service.py — export_skill_drafts.

Uses:
- in-memory SQLite (via monkey-patching get_engine)
- tmp_path fixture for file output directory
- unittest.mock to patch settings.exports_path and get_engine
"""
import pytest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch, MagicMock

from sqlmodel import SQLModel, Session, create_engine, select

# Import all models so SQLModel registers their metadata before create_all
from app.models.repository import Repository
from app.models.pull_request import PullRequest
from app.models.review import Review, ReviewComment, IssueComment, ChangedFile
from app.models.review_record import ReviewRecord, ReviewerProfile
from app.models.norm_candidate import NormCandidate, CandidateEvidence
from app.models.skill_draft import SkillDraft
from app.models.sync_job import SyncJob, SyncCheckpoint

from app.services.export_service import export_skill_drafts


# ── Shared helpers ─────────────────────────────────────────────────────────────

def _make_engine():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    SQLModel.metadata.create_all(engine)
    return engine


def _make_repo(session) -> Repository:
    repo = Repository(
        github_id=7001,
        owner="acme",
        name="backend",
        full_name="acme/backend",
        is_active=True,
    )
    session.add(repo)
    session.flush()
    return repo


def _make_candidate(
    session,
    *,
    repo_id=None,
    scope_type="core",
    status="accepted",
    title="Use constants for magic numbers",
    statement="Replace inline numeric literals with named constants.",
    evidence_count=3,
    applies_to=None,
    rationale=None,
    primary_reviewer_summary=None,
) -> NormCandidate:
    c = NormCandidate(
        repo_id=repo_id,
        title=title,
        statement=statement,
        rationale=rationale,
        scope_type=scope_type,
        status=status,
        evidence_count=evidence_count,
        applies_to=applies_to,
        primary_reviewer_summary=primary_reviewer_summary,
    )
    session.add(c)
    session.flush()
    return c


# ── Fixture: in-memory engine + patched settings ──────────────────────────────

@pytest.fixture()
def mem_engine():
    return _make_engine()


@pytest.fixture()
def patched_export(mem_engine, tmp_path):
    """
    Yield a helper (session, run_export) where run_export() calls
    export_skill_drafts with fully patched engine and settings.
    """
    mock_settings = MagicMock()
    mock_settings.exports_path = tmp_path

    def run_export(repo_id=None):
        with patch("app.services.export_service.get_engine", return_value=mem_engine), \
             patch("app.services.export_service.get_settings", return_value=mock_settings):
            return export_skill_drafts(repo_id)

    with Session(mem_engine) as session:
        yield session, run_export


# ── Tests ─────────────────────────────────────────────────────────────────────

class TestCoreSkillDraftGeneration:
    """When there are accepted core candidates, a core SKILL.md should be generated."""

    def test_core_draft_created_for_core_candidates(self, patched_export, tmp_path):
        session, run_export = patched_export

        _make_candidate(session, scope_type="core", status="accepted",
                        title="Use constants for magic numbers",
                        statement="Replace inline numeric literals with named constants.")
        _make_candidate(session, scope_type="core", status="accepted",
                        title="Always handle errors explicitly",
                        statement="Do not swallow exceptions silently; log or propagate them.")
        session.commit()

        paths = run_export(repo_id=None)

        assert len(paths) == 1
        path = paths[0]
        assert path.exists(), f"Expected file at {path}"
        assert path.suffix == ".md"
        content = path.read_text(encoding="utf-8")
        assert "Core Review Skill" in content
        assert "Use constants for magic numbers" in content
        assert "Always handle errors explicitly" in content

    def test_core_draft_filename_contains_core_slug(self, patched_export, tmp_path):
        session, run_export = patched_export

        _make_candidate(session, scope_type="core", status="accepted")
        session.commit()

        paths = run_export(repo_id=None)
        assert len(paths) == 1
        assert "skill-core-" in paths[0].name

    def test_core_draft_persisted_in_db(self, patched_export, tmp_path, mem_engine):
        session, run_export = patched_export

        _make_candidate(session, scope_type="core", status="accepted")
        session.commit()

        run_export(repo_id=None)

        with Session(mem_engine) as s2:
            drafts = s2.exec(select(SkillDraft)).all()
        assert len(drafts) == 1
        assert drafts[0].scope_type == "core"
        assert drafts[0].scope_key == "core"

    def test_draft_candidates_counted_correctly(self, patched_export, tmp_path, mem_engine):
        session, run_export = patched_export

        for i in range(3):
            _make_candidate(session, scope_type="core", status="accepted",
                            title=f"Norm {i}", statement=f"Statement for norm {i}.")
        session.commit()

        run_export(repo_id=None)

        with Session(mem_engine) as s2:
            draft = s2.exec(select(SkillDraft)).first()
        assert draft.source_candidate_count == 3


class TestRepoSkillDraftGeneration:
    """When there are accepted repo-scoped candidates, per-repo SKILL.md files should be generated."""

    def test_repo_draft_created_for_repo_candidates(self, patched_export, tmp_path):
        session, run_export = patched_export
        repo = _make_repo(session)

        _make_candidate(session, repo_id=repo.id, scope_type="repo", status="accepted",
                        title="Follow our Go error-wrapping convention",
                        statement="Use fmt.Errorf with %%w to preserve error chains.")
        session.commit()

        paths = run_export(repo_id=repo.id)

        assert len(paths) == 1
        path = paths[0]
        assert path.exists()
        content = path.read_text(encoding="utf-8")
        assert "acme/backend" in content
        assert "Follow our Go error-wrapping convention" in content

    def test_repo_draft_filename_contains_repo_slug(self, patched_export, tmp_path):
        session, run_export = patched_export
        repo = _make_repo(session)

        _make_candidate(session, repo_id=repo.id, scope_type="repo", status="accepted",
                        title="Log at appropriate level",
                        statement="Use DEBUG for internal state; INFO for lifecycle events.")
        session.commit()

        paths = run_export(repo_id=repo.id)
        assert len(paths) == 1
        # slug of "acme/backend" -> "acme-backend"
        assert "acme-backend" in paths[0].name

    def test_only_accepted_repo_candidates_included(self, patched_export, tmp_path):
        """draft and rejected candidates must be excluded."""
        session, run_export = patched_export
        repo = _make_repo(session)

        _make_candidate(session, repo_id=repo.id, scope_type="repo", status="accepted",
                        title="Accepted norm", statement="This one should appear in the draft.")
        _make_candidate(session, repo_id=repo.id, scope_type="repo", status="draft",
                        title="Draft norm", statement="This should not appear yet.")
        _make_candidate(session, repo_id=repo.id, scope_type="repo", status="rejected",
                        title="Rejected norm", statement="This was rejected.")
        session.commit()

        paths = run_export(repo_id=repo.id)

        assert len(paths) == 1
        content = paths[0].read_text(encoding="utf-8")
        assert "Accepted norm" in content
        assert "Draft norm" not in content
        assert "Rejected norm" not in content


class TestNoAcceptedCandidates:
    """When there are no accepted candidates at all, no files should be generated."""

    def test_no_output_when_no_candidates(self, patched_export, tmp_path):
        session, run_export = patched_export
        session.commit()  # empty DB

        paths = run_export(repo_id=None)

        assert paths == []
        md_files = list(tmp_path.glob("*.md"))
        assert md_files == [], f"Unexpected .md files: {md_files}"

    def test_no_output_when_candidates_are_draft_only(self, patched_export, tmp_path):
        session, run_export = patched_export

        _make_candidate(session, scope_type="core", status="draft",
                        title="Draft norm", statement="Not yet accepted.")
        session.commit()

        paths = run_export(repo_id=None)

        assert paths == []

    def test_no_output_when_all_candidates_rejected(self, patched_export, tmp_path):
        session, run_export = patched_export

        _make_candidate(session, scope_type="core", status="rejected",
                        title="Rejected norm", statement="Was rejected by reviewer.")
        session.commit()

        paths = run_export(repo_id=None)

        assert paths == []

    def test_no_repo_draft_when_no_accepted_repo_candidates(self, patched_export, tmp_path):
        """Even with a valid repo, no repo draft if zero accepted repo candidates."""
        session, run_export = patched_export
        repo = _make_repo(session)

        # Only draft repo candidate
        _make_candidate(session, repo_id=repo.id, scope_type="repo", status="draft",
                        title="Some draft", statement="Still being reviewed by team.")
        session.commit()

        paths = run_export(repo_id=repo.id)

        # No core accepted either, so zero files
        assert paths == []


class TestMarkdownContent:
    """Verify key structural elements of generated Markdown."""

    def test_applies_to_tag_appears_in_core_draft(self, patched_export, tmp_path):
        session, run_export = patched_export

        _make_candidate(session, scope_type="core", status="accepted",
                        title="Type-hint all public APIs",
                        statement="Every public function must carry full type annotations.",
                        applies_to="Python")
        session.commit()

        paths = run_export(repo_id=None)
        content = paths[0].read_text(encoding="utf-8")
        assert "applies to: Python" in content

    def test_rationale_appears_when_present(self, patched_export, tmp_path):
        session, run_export = patched_export

        _make_candidate(session, scope_type="core", status="accepted",
                        title="Prefer composition over inheritance",
                        statement="Favour small, composable objects over deep class hierarchies.",
                        rationale="Reduces coupling and makes individual components easier to test.")
        session.commit()

        paths = run_export(repo_id=None)
        content = paths[0].read_text(encoding="utf-8")
        assert "Reduces coupling" in content

    def test_evidence_count_appears(self, patched_export, tmp_path):
        session, run_export = patched_export

        _make_candidate(session, scope_type="core", status="accepted",
                        evidence_count=7,
                        title="Keep functions short and focused",
                        statement="Functions should do one thing and fit within 40 lines.")
        session.commit()

        paths = run_export(repo_id=None)
        content = paths[0].read_text(encoding="utf-8")
        assert "7" in content

    def test_generated_at_appears_in_draft(self, patched_export, tmp_path):
        session, run_export = patched_export

        _make_candidate(session, scope_type="core", status="accepted",
                        title="Consistent logging format",
                        statement="Use structured JSON logging with standard field names.")
        session.commit()

        paths = run_export(repo_id=None)
        content = paths[0].read_text(encoding="utf-8")
        assert "Generated:" in content
