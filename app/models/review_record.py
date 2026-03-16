from datetime import datetime
from typing import Optional, List
from sqlmodel import Field, SQLModel, Relationship


class ReviewRecord(SQLModel, table=True):
    """Normalized first-class entity that combines review comments / issue comments
    with PR context. This is the main browseable entity in M1."""

    __tablename__ = "review_records"

    id: Optional[int] = Field(default=None, primary_key=True)
    repo_id: int = Field(foreign_key="repositories.id", index=True)
    pull_request_id: int = Field(foreign_key="pull_requests.id", index=True)

    # Source
    source_type: str  # review_comment / issue_comment / review_body
    source_id: int    # GitHub ID of the source comment/review

    # Reviewer
    reviewer_login: str = Field(index=True)

    # PR info (denormalized for browsing)
    pr_number: int
    pr_title: str
    pr_author_login: str
    pr_html_url: str

    # Comment content
    comment_body: str
    comment_summary: Optional[str] = None  # AI-generated summary

    # Code location (from review_comment)
    file_path: Optional[str] = None
    line_start: Optional[int] = None
    line_end: Optional[int] = None
    diff_hunk: Optional[str] = None

    # Review state when this comment was made
    review_state: Optional[str] = None  # APPROVED / CHANGES_REQUESTED / COMMENTED

    github_created_at: datetime
    github_updated_at: datetime
    created_at: datetime = Field(default_factory=datetime.utcnow)

    # Relations
    repository: Optional["Repository"] = Relationship(back_populates="review_records")
    pull_request: Optional["PullRequest"] = Relationship(back_populates="review_records")
    candidate_evidences: List["CandidateEvidence"] = Relationship(back_populates="review_record")


class ReviewerProfile(SQLModel, table=True):
    __tablename__ = "reviewer_profiles"

    id: Optional[int] = Field(default=None, primary_key=True)
    repo_id: int = Field(foreign_key="repositories.id", index=True)
    reviewer_login: str
    total_reviews: int = 0
    total_comments: int = 0
    focus_areas_json: Optional[str] = None   # JSON list of topic labels
    style_summary: Optional[str] = None       # AI-generated
    updated_at: datetime = Field(default_factory=datetime.utcnow)
