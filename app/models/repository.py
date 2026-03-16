from datetime import datetime
from typing import Optional, List
from sqlmodel import Field, SQLModel, Relationship


class Repository(SQLModel, table=True):
    __tablename__ = "repositories"

    id: Optional[int] = Field(default=None, primary_key=True)
    github_id: int = Field(unique=True, index=True)
    owner: str
    name: str
    full_name: str = Field(unique=True, index=True)
    description: Optional[str] = None
    default_branch: str = "main"
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Relations
    pull_requests: List["PullRequest"] = Relationship(back_populates="repository")
    review_records: List["ReviewRecord"] = Relationship(back_populates="repository")
    norm_candidates: List["NormCandidate"] = Relationship(back_populates="repository")
    sync_checkpoints: List["SyncCheckpoint"] = Relationship(back_populates="repository")
