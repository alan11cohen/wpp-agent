from dataclasses import dataclass
from datetime import datetime, timedelta

from app.db import get_connection


@dataclass
class BookingSession:
    wa_id: str
    tenant_id: str
    state: str
    draft_date: str | None
    draft_time: str | None
    party_size: int | None
    customer_name: str | None
    property_id: int | None = None


def get_session(wa_id: str, tenant_id: str) -> BookingSession | None:
    with get_connection() as conn:
        row = conn.execute(
            """SELECT wa_id, tenant_id, state, draft_date, draft_time,
                      party_size, customer_name, property_id, updated_at
               FROM booking_sessions WHERE wa_id = ? AND tenant_id = ?""",
            (wa_id, tenant_id),
        ).fetchone()
    if not row:
        return None
    updated = datetime.fromisoformat(row["updated_at"])
    ttl = get_settings_ttl_minutes()
    if datetime.utcnow() - updated > timedelta(minutes=ttl):
        clear_session(wa_id, tenant_id)
        return None
    return BookingSession(
        wa_id=row["wa_id"],
        tenant_id=row["tenant_id"],
        state=row["state"],
        draft_date=row["draft_date"],
        draft_time=row["draft_time"],
        party_size=row["party_size"],
        customer_name=row["customer_name"],
        property_id=row["property_id"],
    )


def get_settings_ttl_minutes() -> int:
    from app.config import get_settings

    return get_settings().booking_session_ttl_minutes


def upsert_session(session: BookingSession) -> None:
    now = datetime.utcnow().isoformat()
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO booking_sessions
               (wa_id, tenant_id, state, draft_date, draft_time, party_size,
                customer_name, property_id, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(wa_id, tenant_id) DO UPDATE SET
                 state=excluded.state,
                 draft_date=excluded.draft_date,
                 draft_time=excluded.draft_time,
                 party_size=excluded.party_size,
                 customer_name=excluded.customer_name,
                 property_id=excluded.property_id,
                 updated_at=excluded.updated_at""",
            (
                session.wa_id,
                session.tenant_id,
                session.state,
                session.draft_date,
                session.draft_time,
                session.party_size,
                session.customer_name,
                session.property_id,
                now,
            ),
        )


def clear_session(wa_id: str, tenant_id: str) -> None:
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM booking_sessions WHERE wa_id = ? AND tenant_id = ?",
            (wa_id, tenant_id),
        )
