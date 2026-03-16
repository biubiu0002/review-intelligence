import uvicorn
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from app.config import get_settings
from app.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    # startup
    settings = get_settings()
    settings.exports_path.mkdir(parents=True, exist_ok=True)
    init_db()
    from app.jobs.runner import start_runner
    start_runner()
    yield
    # shutdown
    from app.jobs.runner import stop_runner
    stop_runner()


app = FastAPI(title="Review Intelligence", version="0.1.0", lifespan=lifespan)

BASE_DIR = Path(__file__).parent
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

# Register routers
from app.routers import repos, records, candidates, skill_drafts, jobs, settings as settings_router  # noqa: E402

app.include_router(repos.router)
app.include_router(records.router)
app.include_router(candidates.router)
app.include_router(skill_drafts.router)
app.include_router(jobs.router)
app.include_router(settings_router.router)


@app.get("/")
def root(request: Request):
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/repos")


def run():
    settings = get_settings()
    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=True)


if __name__ == "__main__":
    run()
