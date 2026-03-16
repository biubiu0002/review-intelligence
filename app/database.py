from pathlib import Path

from sqlmodel import SQLModel, create_engine, Session

from app.config import get_settings

_engine = None


def get_engine():
    global _engine
    if _engine is None:
        settings = get_settings()
        db_path = settings.db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        _engine = create_engine(
            f"sqlite:///{db_path}",
            connect_args={"check_same_thread": False},
        )
    return _engine


def init_db():
    # Import all models so SQLModel registers their metadata
    from app.models import (  # noqa: F401
        repository,
        pull_request,
        review,
        review_record,
        norm_candidate,
        skill_draft,
        sync_job,
    )
    SQLModel.metadata.create_all(get_engine())


def get_session():
    with Session(get_engine()) as session:
        yield session
