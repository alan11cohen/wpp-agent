from datetime import date, datetime, time, timedelta

from app.booking.parse import get_tz
from app.booking.reservations import covers_for_slot
from app.config import get_settings


def _parse_hhmm(value: str) -> time:
    h, m = value.split(":")
    return time(int(h), int(m))


def _closed_weekdays() -> set[int]:
    raw = get_settings().booking_closed_weekdays
    if not raw.strip():
        return {6}
    return {int(x.strip()) for x in raw.split(",") if x.strip().isdigit()}


def _service_windows() -> list[tuple[time, time]]:
    s = get_settings()
    return [
        (_parse_hhmm(s.booking_lunch_start), _parse_hhmm(s.booking_lunch_end)),
        (_parse_hhmm(s.booking_dinner_start), _parse_hhmm(s.booking_dinner_end)),
    ]


def _iter_slots(for_date: date) -> list[datetime]:
    settings = get_settings()
    tz = get_tz()
    step = timedelta(minutes=settings.booking_slot_minutes)
    slots: list[datetime] = []

    for start, end in _service_windows():
        current = datetime.combine(for_date, start, tzinfo=tz)
        end_dt = datetime.combine(for_date, end, tzinfo=tz)
        while current <= end_dt:
            slots.append(current)
            current += step
    return slots


def is_day_open(for_date: date) -> bool:
    return for_date.weekday() not in _closed_weekdays()


def min_booking_datetime() -> datetime:
    settings = get_settings()
    tz = get_tz()
    return datetime.now(tz) + timedelta(hours=settings.booking_min_advance_hours)


def available_slots(tenant_id: str, for_date: date, *, party_size: int = 2) -> list[datetime]:
    if not is_day_open(for_date):
        return []

    settings = get_settings()
    min_dt = min_booking_datetime()
    result: list[datetime] = []

    for slot in _iter_slots(for_date):
        if slot < min_dt:
            continue
        used = covers_for_slot(tenant_id, slot)
        if used + party_size <= settings.booking_max_covers_per_slot:
            result.append(slot)
    return result


def format_slot(dt: datetime) -> str:
    return dt.strftime("%H:%M")


def format_slots_list(slots: list[datetime], limit: int = 8) -> str:
    if not slots:
        return "No hay turnos disponibles."
    shown = slots[:limit]
    text = ", ".join(format_slot(s) for s in shown)
    if len(slots) > limit:
        text += f" (+{len(slots) - limit} más)"
    return text


def is_slot_available(tenant_id: str, starts_at: datetime, party_size: int) -> bool:
    if not is_day_open(starts_at.date()):
        return False
    if starts_at < min_booking_datetime():
        return False
    settings = get_settings()
    used = covers_for_slot(tenant_id, starts_at)
    return used + party_size <= settings.booking_max_covers_per_slot
