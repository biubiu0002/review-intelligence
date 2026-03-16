from datetime import datetime
from typing import Optional
from sqlmodel import Field, SQLModel


class SkillDraft(SQLModel, table=True):
    __tablename__ = "skill_drafts"

    id: Optional[int] = Field(default=None, primary_key=True)
    scope_type: str          # core / repo
    scope_key: str           # "core" or repo full_name
    name: str
    content_markdown: str
    source_candidate_count: int = 0
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    export_path: Optional[str] = None
