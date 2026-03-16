from datetime import datetime
from typing import Optional
from sqlmodel import Field, SQLModel, Relationship


class SyncJob(SQLModel, table=True):
    __tablename__ = "sync_jobs"

    id: Optional[int] = Field(default=None, primary_key=True)
    # bootstrap / incremental_sync / relearn / export
    job_type: str
    # pending / running / completed / failed
    status: str = "pending"
    # JSON: {"repo_id": 1, "full_name": "org/repo", ...}
    scope_json: Optional[str] = None
    summary: Optional[str] = None
    error_message: Optional[str] = None

    created_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None


class SyncCheckpoint(SQLModel, table=True):
    """Stores per-repo sync watermarks."""

    __tablename__ = "sync_checkpoints"

    id: Optional[int] = Field(default=None, primary_key=True)
    repo_id: int = Field(foreign_key="repositories.id", index=True, unique=True)
    last_synced_at: Optional[datetime] = None
    # Latest PR updated_at seen during last sync
    last_pr_updated_at: Optional[datetime] = None
    last_learn_at: Optional[datetime] = None

    repository: Optional["Repository"] = Relationship(back_populates="sync_checkpoints")
