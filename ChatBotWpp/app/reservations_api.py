import asyncio
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Header, HTTPException, Query

from app.booking.reservations import cancel_reservation, get_reservation, list_reservations
from app.integrations.google_calendar import delete_visit_event
from app.integrations.google_store import is_google_connected
from app.booking.parse import get_tz
from app.config import get_settings
from app.documents import _check_admin

router = APIRouter(prefix="/api/restaurant", tags=["reservations"])


@router.get("/reservations")
async def get_reservations(
    day: str | None = Query(None, description="Fecha YYYY-MM-DD del turno"),
    upcoming_days: int | None = Query(
        None,
        ge=1,
        le=90,
        description="Si no hay day: próximos N días desde hoy",
    ),
    x_api_key: str | None = Header(None, alias="X-API-Key"),
):
    """Lista reservas confirmadas (por día del turno o próximas)."""
    _check_admin(x_api_key)
    settings = get_settings()
    tz = get_tz()
    now = datetime.now(tz)

    if day:
        try:
            target = date.fromisoformat(day)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Fecha inválida (use YYYY-MM-DD)") from exc
        start = datetime.combine(target, datetime.min.time(), tzinfo=tz)
        end = start + timedelta(days=1)
        mode = "day"
        label = target.isoformat()
    else:
        days = upcoming_days or 30
        start = datetime.combine(now.date(), datetime.min.time(), tzinfo=tz)
        end = start + timedelta(days=days)
        mode = "upcoming"
        label = f"{now.date().isoformat()}+{days}d"

    rows = await asyncio.to_thread(
        list_reservations,
        settings.tenant_id,
        start.isoformat(),
        end.isoformat(),
    )
    return {
        "mode": mode,
        "date": label,
        "reservations": rows,
    }


@router.delete("/reservations/{reservation_id}")
async def delete_reservation(
    reservation_id: int,
    x_api_key: str | None = Header(None, alias="X-API-Key"),
):
    _check_admin(x_api_key)
    settings = get_settings()
    row = await asyncio.to_thread(get_reservation, settings.tenant_id, reservation_id)
    if not row or row.get("status") != "confirmed":
        raise HTTPException(status_code=404, detail="Reserva no encontrada")

    if row.get("google_calendar_event_id") and is_google_connected(settings.tenant_id):
        await asyncio.to_thread(
            delete_visit_event,
            settings.tenant_id,
            row["google_calendar_event_id"],
        )

    ok = await asyncio.to_thread(cancel_reservation, settings.tenant_id, reservation_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Reserva no encontrada")
    return {"status": "cancelled", "id": reservation_id}
