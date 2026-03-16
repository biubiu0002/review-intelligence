from datetime import datetime
from typing import Optional, List
from sqlmodel import Field, SQLModel, Relationship


class NormCandidate(SQLModel, table=True):
    __tablename__ = "norm_candidates"

    id: Optional[int] = Field(default=None, primary_key=True)
    # Source repo (None means cross-repo / core)
    repo_id: Optional[int] = Field(default=None, foreign_key="repositories.id", index=True)

    title: str
    statement: str
    rationale: Optional[str] = None

    # core: shared across repos | repo: repo-specific
    scope_type: str = "core"   # core / repo
    # draft -> accepted -> rejected
    status: str = "draft"      # draft / accepted / rejected

    evidence_count: int = 0
    primary_reviewer_summary: Optional[str] = None  # short summary of main reviewers
    applies_to: Optional[str] = None                 # e.g. "Go", "Python", "API design"

    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    repository: Optional["Repository"] = Relationship(back_populates="norm_candidates")
    evidences: List["CandidateEvidence"] = Relationship(back_populates="candidate")


class CandidateEvidence(SQLModel, table=True):
    __tablename__ = "candidate_evidences"

    id: Optional[int] = Field(default=None, primary_key=True)
    candidate_id: int = Field(foreign_key="norm_candidates.id", index=True)
    review_record_id: int = Field(foreign_key="review_records.id", index=True)
    relevance_note: Optional[str] = None

    candidate: Optional["NormCandidate"] = Relationship(back_populates="evidences")
    review_record: Optional["ReviewRecord"] = Relationship(back_populates="candidate_evidences")
