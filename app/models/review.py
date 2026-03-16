from datetime import datetime
from typing import Optional, List
from sqlmodel import Field, SQLModel, Relationship


class Review(SQLModel, table=True):
    __tablename__ = "reviews"

    id: Optional[int] = Field(default=None, primary_key=True)
    github_id: int = Field(index=True)
    pull_request_id: int = Field(foreign_key="pull_requests.id", index=True)
    reviewer_login: str
    state: str  # APPROVED / CHANGES_REQUESTED / COMMENTED / DISMISSED
    body: Optional[str] = None
    html_url: str
    github_submitted_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

    pull_request: Optional["PullRequest"] = Relationship(back_populates="reviews")


class ReviewComment(SQLModel, table=True):
    __tablename__ = "review_comments"

    id: Optional[int] = Field(default=None, primary_key=True)
    github_id: int = Field(index=True)
    pull_request_id: int = Field(foreign_key="pull_requests.id", index=True)
    review_github_id: Optional[int] = None
    reviewer_login: str
    body: str
    path: Optional[str] = None          # file path
    position: Optional[int] = None      # diff position (may be null for outdated)
    original_position: Optional[int] = None
    commit_id: Optional[str] = None
    diff_hunk: Optional[str] = None
    line: Optional[int] = None
    start_line: Optional[int] = None
    html_url: str
    in_reply_to_id: Optional[int] = None
    github_created_at: datetime
    github_updated_at: datetime
    created_at: datetime = Field(default_factory=datetime.utcnow)

    pull_request: Optional["PullRequest"] = Relationship(back_populates="review_comments")


class IssueComment(SQLModel, table=True):
    __tablename__ = "issue_comments"

    id: Optional[int] = Field(default=None, primary_key=True)
    github_id: int = Field(index=True)
    pull_request_id: int = Field(foreign_key="pull_requests.id", index=True)
    author_login: str
    body: str
    html_url: str
    github_created_at: datetime
    github_updated_at: datetime
    created_at: datetime = Field(default_factory=datetime.utcnow)

    pull_request: Optional["PullRequest"] = Relationship(back_populates="issue_comments")


class ChangedFile(SQLModel, table=True):
    __tablename__ = "changed_files"

    id: Optional[int] = Field(default=None, primary_key=True)
    pull_request_id: int = Field(foreign_key="pull_requests.id", index=True)
    filename: str
    status: str  # added / removed / modified / renamed
    additions: int = 0
    deletions: int = 0
    changes: int = 0
    previous_filename: Optional[str] = None

    pull_request: Optional["PullRequest"] = Relationship(back_populates="changed_files")
