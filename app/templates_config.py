"""Shared Jinja2Templates instance with custom filters registered."""
from pathlib import Path
from fastapi.templating import Jinja2Templates
import markdown as _md
from markupsafe import Markup

_BASE_DIR = Path(__file__).parent

templates = Jinja2Templates(directory=str(_BASE_DIR / "templates"))
templates.env.filters["render_md"] = lambda text: Markup(
    _md.markdown(text or "", extensions=["fenced_code", "tables", "nl2br"])
)
