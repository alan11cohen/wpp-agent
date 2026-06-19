import logging
from urllib.parse import quote_plus

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import RedirectResponse

from app.config import get_settings
from app.integrations.google_calendar import (
    exchange_code_for_tokens,
    get_authorization_url,
    google_configured,
)
from app.integrations.google_store import (
    clear_google_integration,
    is_google_connected,
    save_google_integration,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/oauth/google", tags=["google-oauth"])


@router.get("/status")
async def google_status():
    settings = get_settings()
    return {
        "configured": google_configured(),
        "connected": is_google_connected(settings.tenant_id),
        "redirect_uri": settings.google_redirect_uri,
    }


@router.get("/start")
async def google_start():
    if not google_configured():
        raise HTTPException(
            status_code=503,
            detail="Configurá GOOGLE_CLIENT_ID y GOOGLE_CLIENT_SECRET en .env",
        )
    settings = get_settings()
    url = get_authorization_url(settings.tenant_id)
    return RedirectResponse(url)


@router.get("/callback")
async def google_callback(
    code: str | None = Query(None),
    state: str | None = Query(None),
    error: str | None = Query(None),
):
    settings = get_settings()
    frontend = settings.frontend_url.rstrip("/")

    if error:
        return RedirectResponse(f"{frontend}/?calendar=error&message={error}")
    if not code:
        raise HTTPException(status_code=400, detail="Falta código de autorización")

    tenant_id = state or settings.tenant_id
    try:
        refresh_token = exchange_code_for_tokens(code, tenant_id)
        save_google_integration(tenant_id, refresh_token)
    except Exception as exc:
        logger.exception("Error OAuth Google")
        return RedirectResponse(f"{frontend}/?calendar=error&message={quote_plus(str(exc))}")

    return RedirectResponse(f"{frontend}/?calendar=connected")


@router.post("/disconnect")
async def google_disconnect():
    settings = get_settings()
    clear_google_integration(settings.tenant_id)
    return {"status": "disconnected"}
