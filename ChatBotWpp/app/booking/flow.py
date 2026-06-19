import logging
from datetime import date, datetime

from app.booking.availability import (
    available_slots,
    format_slot,
    format_slots_list,
    is_day_open,
    is_slot_available,
)
from app.booking.intent import (
    is_booking_intent,
    is_cancel_intent,
    is_confirm_no,
    is_confirm_yes,
    parse_party_size,
)
from app.booking.parse import get_tz, parse_date, parse_time
from app.booking.reservations import create_reservation
from app.booking.session import BookingSession, clear_session, get_session, upsert_session
from app.config import get_settings

logger = logging.getLogger(__name__)

STATE_IDLE = "idle"
STATE_DATE = "awaiting_date"
STATE_TIME = "awaiting_time"
STATE_PARTY = "awaiting_party"
STATE_NAME = "awaiting_name"
STATE_CONFIRM = "awaiting_confirm"


def _save(session: BookingSession) -> None:
    upsert_session(session)


def _weekday_name(d: date) -> str:
    names = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
    return names[d.weekday()]


def start_session(wa_id: str, tenant_id: str) -> str:
    settings = get_settings()
    session = BookingSession(
        wa_id=wa_id,
        tenant_id=tenant_id,
        state=STATE_DATE,
        draft_date=None,
        draft_time=None,
        party_size=None,
        customer_name=None,
    )
    _save(session)
    return (
        f"¡Genial! Reservamos en *{settings.restaurant_name}*.\n\n"
        "¿Para qué *día* querés venir? (ej: *viernes*, *mañana*, *15/06*)\n\n"
        "En cualquier momento escribí *cancelar* para salir."
    )


def handle_booking_message(
    wa_id: str,
    tenant_id: str,
    text: str,
    sender_name: str | None,
) -> str | None:
    """
    Procesa mensaje si hay sesión de reserva activa o intención de reservar.
    Retorna respuesta o None para delegar al agente RAG.
    """
    settings = get_settings()
    session = get_session(wa_id, tenant_id)
    stripped = text.strip()

    if is_cancel_intent(stripped):
        if session:
            clear_session(wa_id, tenant_id)
            return "Reserva cancelada. Si querés menú u otra consulta, escribime."
        return None

    if session is None:
        if not is_booking_intent(stripped):
            return None
        return start_session(wa_id, tenant_id)

    if session.state == STATE_DATE:
        return _handle_date(session, stripped, settings.restaurant_name)

    if session.state == STATE_TIME:
        return _handle_time(session, stripped)

    if session.state == STATE_PARTY:
        return _handle_party(session, stripped)

    if session.state == STATE_NAME:
        return _handle_name(session, stripped, sender_name)

    if session.state == STATE_CONFIRM:
        return _handle_confirm(session, stripped, wa_id)

    clear_session(wa_id, tenant_id)
    return start_session(wa_id, tenant_id)


def _handle_date(session: BookingSession, text: str, restaurant_name: str) -> str:
    parsed = parse_date(text)
    if not parsed:
        return (
            "No entendí la fecha. Probá con *viernes*, *mañana* o *20/06*."
        )

    if not is_day_open(parsed):
        session.state = STATE_DATE
        _save(session)
        return f"Ese día ({_weekday_name(parsed)}) estamos *cerrados*. ¿Probás otro día?"

    session.draft_date = parsed.isoformat()
    session.state = STATE_TIME
    _save(session)

    slots = available_slots(session.tenant_id, parsed)
    if not slots:
        session.state = STATE_DATE
        session.draft_date = None
        _save(session)
        return (
            f"No quedan turnos para el {parsed.strftime('%d/%m')}. "
            "¿Querés probar otro día?"
        )

    return (
        f"Perfecto, *{_weekday_name(parsed)} {parsed.strftime('%d/%m')}*.\n\n"
        f"¿A qué *hora*? Disponibles: {format_slots_list(slots)}"
    )


def _handle_time(session: BookingSession, text: str) -> str:
    if not session.draft_date:
        session.state = STATE_DATE
        _save(session)
        return "Empecemos de nuevo. ¿Para qué día querés reservar?"

    for_date = date.fromisoformat(session.draft_date)
    parsed_t = parse_time(text, for_date=for_date)
    if not parsed_t:
        slots = available_slots(session.tenant_id, for_date)
        return (
            "No entendí la hora. Escribí algo como *21:00* o *21*.\n\n"
            f"Disponibles: {format_slots_list(slots)}"
        )

    tz = get_tz()
    starts_at = datetime.combine(for_date, parsed_t, tzinfo=tz)

    if not is_slot_available(session.tenant_id, starts_at, party_size=1):
        slots = available_slots(session.tenant_id, for_date)
        return (
            f"Ese horario ({format_slot(starts_at)}) no está disponible.\n\n"
            f"Probá: {format_slots_list(slots)}"
        )

    session.draft_time = starts_at.isoformat()
    session.state = STATE_PARTY
    _save(session)
    return "¿Para cuántas *personas*? (ej: 2, 4)"


def _handle_party(session: BookingSession, text: str) -> str:
    size = parse_party_size(text)
    if not size:
        return "Indicá un número de personas (entre 1 y 20), por ejemplo *4*."

    session.party_size = size
    session.state = STATE_NAME
    _save(session)
    return "¿A *nombre* de quién va la reserva?"


def _handle_name(session: BookingSession, text: str, sender_name: str | None) -> str:
    name = text.strip()
    if len(name) < 2:
        if sender_name:
            name = sender_name
        else:
            return "Escribí el nombre para la reserva (ej: *María García*)."

    session.customer_name = name[:80]
    session.state = STATE_CONFIRM
    _save(session)
    return _confirmation_summary(session)


def _confirmation_summary(session: BookingSession) -> str:
    assert session.draft_time and session.party_size and session.customer_name
    starts_at = datetime.fromisoformat(session.draft_time)
    d = starts_at.date()
    return (
        f"*Resumen de reserva*\n"
        f"📅 {_weekday_name(d)} {d.strftime('%d/%m/%Y')}\n"
        f"🕐 {format_slot(starts_at)}\n"
        f"👥 {session.party_size} personas\n"
        f"📝 {session.customer_name}\n\n"
        "Respondé *sí* para confirmar o *no* para cancelar."
    )


def _handle_confirm(session: BookingSession, text: str, wa_id: str) -> str:
    if is_confirm_no(text):
        clear_session(wa_id, session.tenant_id)
        return "No guardé la reserva. Si querés intentar de nuevo, escribí *reservar*."

    if not is_confirm_yes(text):
        return "Respondé *sí* para confirmar la reserva o *no* para cancelar."

    if not session.draft_time or not session.party_size or not session.customer_name:
        clear_session(wa_id, session.tenant_id)
        return start_session(wa_id, session.tenant_id)

    starts_at = datetime.fromisoformat(session.draft_time)
    if not is_slot_available(session.tenant_id, starts_at, session.party_size):
        clear_session(wa_id, session.tenant_id)
        return (
            "Ese turno se ocupó mientras tanto. Escribí *reservar* y elegimos otro horario."
        )

    settings = get_settings()
    res_id = create_reservation(
        session.tenant_id,
        wa_id,
        session.customer_name,
        session.party_size,
        starts_at,
    )
    clear_session(wa_id, session.tenant_id)

    d = starts_at.date()
    logger.info("Reserva #%s confirmada %s %s", res_id, wa_id, starts_at.isoformat())
    return (
        f"✅ *Reserva confirmada* en {settings.restaurant_name}\n"
        f"Código: #{res_id}\n"
        f"📅 {_weekday_name(d)} {d.strftime('%d/%m/%Y')} a las {format_slot(starts_at)}\n"
        f"👥 {session.party_size} personas — {session.customer_name}\n\n"
        "Te esperamos. Para cancelar, contactá al restaurante."
    )
