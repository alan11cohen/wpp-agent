"""Agenda de visitas a propiedades (reutiliza reglas de slots del restaurante)."""

import logging
from datetime import date, datetime

from app.booking.availability import (
    available_slots,
    format_slot,
    format_slots_list,
    is_day_open,
    is_slot_available,
)
from app.booking.intent import is_cancel_intent, is_confirm_no, is_confirm_yes, parse_party_size
from app.booking.parse import get_tz, parse_date, parse_time
from app.booking.reservations import create_reservation
from app.booking.session import BookingSession, clear_session, get_session, upsert_session
from app.config import get_settings
from app.realestate.criteria import format_property_short
from app.realestate.search import resolve_property_code
from app.realestate.store import get_by_id

logger = logging.getLogger(__name__)

STATE_DATE = "visit_date"
STATE_TIME = "visit_time"
STATE_PARTY = "visit_party"
STATE_NAME = "visit_name"
STATE_CONFIRM = "visit_confirm"


def _weekday_name(d: date) -> str:
    names = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
    return names[d.weekday()]


def is_visit_intent(text: str) -> bool:
    lower = text.lower()
    return any(
        k in lower
        for k in ("visitar", "visita", "ver propiedad", "agendar visita", "coordinar visita")
    )


def start_visit(wa_id: str, tenant_id: str, property_id: int) -> str:
    prop = get_by_id(tenant_id, property_id)
    if not prop:
        return "No encontré esa propiedad."

    session = BookingSession(
        wa_id=wa_id,
        tenant_id=tenant_id,
        state=STATE_DATE,
        draft_date=None,
        draft_time=None,
        party_size=1,
        customer_name=None,
        property_id=property_id,
    )
    upsert_session(session)
    settings = get_settings()
    return (
        f"Agendamos visita a *{prop.code}* en {settings.business_name}.\n"
        f"{prop.title} — {prop.neighborhood}\n\n"
        "¿Qué *día* te viene bien? (ej: viernes, mañana, 15/06)\n"
        "Escribí *cancelar* para salir."
    )


def handle_visit_message(
    wa_id: str,
    tenant_id: str,
    text: str,
    sender_name: str | None,
) -> str | None:
    session = get_session(wa_id, tenant_id)
    stripped = text.strip()

    if is_cancel_intent(stripped):
        if session and session.property_id:
            clear_session(wa_id, tenant_id)
            return "Visita cancelada. ¿Seguimos buscando propiedades?"
        return None

    if session and session.property_id and session.state.startswith("visit_"):
        return _continue_visit(session, stripped, sender_name, wa_id)

    if not is_visit_intent(stripped):
        return None

    prop = resolve_property_code(tenant_id, stripped)
    if not prop:
        return (
            "¿Qué propiedad querés visitar? Indicá el código, ej: *visitar PROP-042* "
            "o *visitar 42*."
        )
    return start_visit(wa_id, tenant_id, prop.id)


def _continue_visit(
    session: BookingSession,
    text: str,
    sender_name: str | None,
    wa_id: str,
) -> str:
    prop = get_by_id(session.tenant_id, session.property_id or 0)
    if not prop:
        clear_session(wa_id, session.tenant_id)
        return "La propiedad ya no está disponible."

    if session.state == STATE_DATE:
        return _handle_date(session, text, prop.code)
    if session.state == STATE_TIME:
        return _handle_time(session, text, prop.code)
    if session.state == STATE_PARTY:
        return _handle_party(session, text)
    if session.state == STATE_NAME:
        return _handle_name(session, text, sender_name)
    if session.state == STATE_CONFIRM:
        return _handle_confirm(session, text, wa_id, prop)
    return start_visit(wa_id, session.tenant_id, prop.id)


def _handle_date(session: BookingSession, text: str, code: str) -> str:
    parsed = parse_date(text)
    if not parsed:
        return "No entendí la fecha. Probá *viernes*, *mañana* o *20/06*."

    if not is_day_open(parsed):
        return f"Cerrado los {_weekday_name(parsed)}. ¿Otro día?"

    session.draft_date = parsed.isoformat()
    session.state = STATE_TIME
    upsert_session(session)
    slots = available_slots(session.tenant_id, parsed, party_size=1)
    if not slots:
        session.state = STATE_DATE
        session.draft_date = None
        upsert_session(session)
        return "No hay turnos ese día. ¿Probás otra fecha?"

    return (
        f"Visita *{code}* el {parsed.strftime('%d/%m')}.\n"
        f"¿A qué *hora*? Disponibles: {format_slots_list(slots)}"
    )


def _handle_time(session: BookingSession, text: str, code: str) -> str:
    for_date = date.fromisoformat(session.draft_date or "")
    parsed_t = parse_time(text, for_date=for_date)
    if not parsed_t:
        slots = available_slots(session.tenant_id, for_date)
        return f"Indicá hora (ej: *11:00*). Disponibles: {format_slots_list(slots)}"

    tz = get_tz()
    starts_at = datetime.combine(for_date, parsed_t, tzinfo=tz)
    if not is_slot_available(session.tenant_id, starts_at, party_size=1):
        slots = available_slots(session.tenant_id, for_date)
        return f"Ese horario no está libre. Probá: {format_slots_list(slots)}"

    session.draft_time = starts_at.isoformat()
    session.state = STATE_PARTY
    upsert_session(session)
    return "¿Cuántas *personas* van a la visita? (ej: 1 o 2)"


def _handle_party(session: BookingSession, text: str) -> str:
    size = parse_party_size(text) or 1
    session.party_size = size
    session.state = STATE_NAME
    upsert_session(session)
    return "¿A *nombre* de quién agendamos la visita?"


def _handle_name(session: BookingSession, text: str, sender_name: str | None) -> str:
    name = text.strip()
    if len(name) < 2:
        name = sender_name or ""
    if len(name) < 2:
        return "Escribí tu nombre completo."
    session.customer_name = name[:80]
    session.state = STATE_CONFIRM
    upsert_session(session)
    return _summary(session)


def _summary(session: BookingSession) -> str:
    prop = get_by_id(session.tenant_id, session.property_id or 0)
    starts_at = datetime.fromisoformat(session.draft_time or "")
    return (
        f"*Confirmar visita*\n"
        f"Propiedad: *{prop.code if prop else '?'}*\n"
        f"📅 {_weekday_name(starts_at.date())} {starts_at.strftime('%d/%m/%Y')} "
        f"🕐 {format_slot(starts_at)}\n"
        f"👥 {session.party_size} persona(s) — {session.customer_name}\n\n"
        "Respondé *sí* o *no*."
    )


def _handle_confirm(session: BookingSession, text: str, wa_id: str, prop) -> str:
    if is_confirm_no(text):
        clear_session(wa_id, session.tenant_id)
        return "Visita no agendada. Podés buscar otras propiedades cuando quieras."

    if not is_confirm_yes(text):
        return "Respondé *sí* para confirmar o *no* para cancelar."

    starts_at = datetime.fromisoformat(session.draft_time or "")
    if not is_slot_available(session.tenant_id, starts_at, session.party_size or 1):
        clear_session(wa_id, session.tenant_id)
        return "Ese turno se ocupó. Escribí *visitar PROP-XXX* para elegir otro horario."

    res_id = create_reservation(
        session.tenant_id,
        wa_id,
        session.customer_name or "Cliente",
        session.party_size or 1,
        starts_at,
        notes=f"Visita {prop.code}",
        property_id=prop.id,
    )

    calendar_note = ""
    try:
        from app.integrations.google_calendar import create_visit_event, google_configured
        from app.integrations.google_store import is_google_connected
        from app.booking.reservations import set_google_event_id

        if google_configured() and is_google_connected(session.tenant_id):
            event_id = create_visit_event(
                session.tenant_id,
                reservation_id=res_id,
                prop=prop,
                customer_name=session.customer_name or "Cliente",
                party_size=session.party_size or 1,
                starts_at=starts_at,
                wa_id=wa_id,
            )
            if event_id:
                set_google_event_id(res_id, session.tenant_id, event_id)
                calendar_note = "\n📅 Agendado en Google Calendar."
        elif google_configured():
            calendar_note = "\n_(Conectá Google Calendar en el panel para sincronizar.)_"
    except Exception:
        logger.exception("Error sincronizando Google Calendar")

    clear_session(wa_id, session.tenant_id)
    settings = get_settings()
    return (
        f"✅ *Visita confirmada* — {settings.business_name}\n"
        f"Código reserva #{res_id}\n"
        f"*{prop.code}* — {prop.title}\n"
        f"{format_property_short(prop).split(chr(10))[1].strip()}\n"
        f"📅 {_weekday_name(starts_at.date())} {starts_at.strftime('%d/%m/%Y')} "
        f"a las {format_slot(starts_at)}\n"
        f"A nombre de {session.customer_name}"
        f"{calendar_note}"
    )
