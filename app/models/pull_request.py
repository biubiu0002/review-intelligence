from datetime import datetime
from typing import Optional, List
from sqlmodel import Field, SQLModel, Relationship


class PullRequest(SQLModel, table=True):
    __tablename__ = "pull_requests"

    id: Optional[int] = Field(default=None, primary_key=True)
    github_id: int = Field(index=True)
    repo_id: int = Field(foreign_key="repositories.id", index=True)
    number: int
    title: str
    body: Optional[str] = None
    author_login: str
    state: str  # open / closed / merged
    base_branch: str
    head_branch: str
    html_url: str
    merged_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    github_created_at: datetime
    github_updated_at: datetime
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Relations
    repository: Optional["Repository"] = Relationship(back_populates="pull_requests")
    reviews: List["Review"] = Relationship(back_populates="pull_request")
    review_comments: List["ReviewComment"] = Relationship(back_populates="pull_request")
    issue_comments: List["IssueComment"] = Relationship(back_populates="pull_request")
    review_records: List["ReviewRecord"] = Relationship(back_populates="pull_request")
    changed_files: List["ChangedFile"] = Relationship(back_populates="pull_request")
