from datetime import date, datetime, time

import dateparser
from zoneinfo import ZoneInfo

from app.config import get_settings


def get_tz() -> ZoneInfo:
    settings = get_settings()
    try:
        return ZoneInfo(settings.timezone)
    except Exception:
        return ZoneInfo("America/Argentina/Buenos_Aires")


def parse_date(text: str, *, base: datetime | None = None) -> date | None:
    settings = get_settings()
    tz = get_tz()
    base_dt = base or datetime.now(tz)
    parsed = dateparser.parse(
        text,
        languages=["es"],
        settings={
            "TIMEZONE": settings.timezone,
            "RETURN_AS_TIMEZONE_AWARE": True,
            "PREFER_DATES_FROM": "future",
            "RELATIVE_BASE": base_dt,
        },
    )
    if not parsed:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=tz)
    return parsed.astimezone(tz).date()


def parse_time(text: str, *, for_date: date) -> time | None:
    settings = get_settings()
    tz = get_tz()
    base = datetime.combine(for_date, time(12, 0), tzinfo=tz)
    parsed = dateparser.parse(
        text,
        languages=["es"],
        settings={
            "TIMEZONE": settings.timezone,
            "RETURN_AS_TIMEZONE_AWARE": True,
            "RELATIVE_BASE": base,
        },
    )
    if not parsed:
        match = __import__("re").search(r"(\d{1,2})[:\.]?(\d{2})?", text)
        if match:
            h, m = int(match.group(1)), int(match.group(2) or 0)
            if 0 <= h <= 23 and 0 <= m <= 59:
                return time(h, m)
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=tz)
    return parsed.astimezone(tz).time()
