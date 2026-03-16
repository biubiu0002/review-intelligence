from fastapi import APIRouter, Request, Form, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from app.templates_config import templates

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("", response_class=HTMLResponse)
def settings_page(request: Request, error: str = ""):
    from app.config import get_settings
    settings = get_settings()
    has_token = bool(settings.github_token)
    has_api_key = bool(settings.anthropic_api_key)
    return templates.TemplateResponse("settings/index.html", {
        "request": request,
        "has_token": has_token,
        "has_api_key": has_api_key,
        "error": error,
    })
