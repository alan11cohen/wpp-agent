import logging
from datetime import datetime, timedelta

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build

from app.config import get_settings
from app.integrations.google_store import (
    get_google_integration,
    is_google_connected,
    pop_pkce_verifier,
    save_pkce_verifier,
)
from app.realestate.store import Property

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/calendar.events"]


def google_configured() -> bool:
    s = get_settings()
    return bool(s.google_client_id and s.google_client_secret)


def _client_config() -> dict:
    s = get_settings()
    return {
        "web": {
            "client_id": s.google_client_id,
            "client_secret": s.google_client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [s.google_redirect_uri],
        }
    }


def build_oauth_flow() -> Flow:
    return Flow.from_client_config(_client_config(), scopes=SCOPES, redirect_uri=get_settings().google_redirect_uri)


def get_authorization_url(tenant_id: str) -> str:
    flow = build_oauth_flow()
    url, _ = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
        state=tenant_id,
    )
    verifier = flow.code_verifier
    if not verifier:
        raise RuntimeError("No se generó code_verifier para OAuth (PKCE).")
    save_pkce_verifier(tenant_id, verifier)
    return url


def exchange_code_for_tokens(code: str, tenant_id: str) -> str:
    code_verifier = pop_pkce_verifier(tenant_id)
    if not code_verifier:
        raise ValueError(
            "La sesión de conexión expiró o ya se usó. Volvé a hacer clic en "
            "'Conectar Google Calendar'."
        )
    flow = build_oauth_flow()
    flow.fetch_token(code=code, code_verifier=code_verifier)
    creds = flow.credentials
    if not creds.refresh_token:
        raise ValueError(
            "Google no devolvió refresh_token. Revocá el acceso en "
            "https://myaccount.google.com/permissions y conectá de nuevo."
        )
    return creds.refresh_token


def _credentials(tenant_id: str) -> Credentials | None:
    data = get_google_integration(tenant_id)
    if not data:
        return None
    s = get_settings()
    return Credentials(
        token=None,
        refresh_token=data["google_refresh_token"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=s.google_client_id,
        client_secret=s.google_client_secret,
        scopes=SCOPES,
    )


def _calendar_service(tenant_id: str):
    creds = _credentials(tenant_id)
    if not creds:
        return None, None
    data = get_google_integration(tenant_id)
    service = build("calendar", "v3", credentials=creds, cache_discovery=False)
    return service, data["google_calendar_id"]


def create_visit_event(
    tenant_id: str,
    *,
    reservation_id: int,
    prop: Property,
    customer_name: str,
    party_size: int,
    starts_at: datetime,
    wa_id: str,
) -> str | None:
    if not is_google_connected(tenant_id):
        logger.info("Google Calendar no conectado para tenant %s", tenant_id)
        return None

    service, calendar_id = _calendar_service(tenant_id)
    if not service:
        return None

    settings = get_settings()
    end_at = starts_at + timedelta(minutes=settings.visit_duration_minutes)
    body = {
        "summary": f"Visita {prop.code} — {customer_name}",
        "description": (
            f"Reserva #{reservation_id}\n"
            f"Propiedad: {prop.code} — {prop.title}\n"
            f"{prop.neighborhood}, {prop.city}\n"
            f"{prop.operation} {prop.currency} {prop.price:,.0f}\n"
            f"Comensales/visitantes: {party_size}\n"
            f"WhatsApp: {wa_id}\n"
            f"Dirección ref.: {prop.address_hint or '—'}"
        ),
        "start": {
            "dateTime": starts_at.isoformat(),
            "timeZone": settings.timezone,
        },
        "end": {
            "dateTime": end_at.isoformat(),
            "timeZone": settings.timezone,
        },
    }

    event = service.events().insert(calendarId=calendar_id, body=body).execute()
    event_id = event.get("id")
    logger.info("Evento Google Calendar creado: %s", event_id)
    return event_id


def delete_visit_event(tenant_id: str, event_id: str) -> None:
    if not event_id or not is_google_connected(tenant_id):
        return
    service, calendar_id = _calendar_service(tenant_id)
    if not service:
        return
    try:
        service.events().delete(calendarId=calendar_id, eventId=event_id).execute()
        logger.info("Evento Google Calendar eliminado: %s", event_id)
    except Exception:
        logger.exception("No se pudo borrar evento %s", event_id)
