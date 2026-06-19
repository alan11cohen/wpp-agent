from datetime import datetime

from app.db import get_connection


def covers_for_slot(tenant_id: str, starts_at: datetime) -> int:
    key = starts_at.isoformat()
    with get_connection() as conn:
        row = conn.execute(
            """SELECT COALESCE(SUM(party_size), 0) FROM reservations
               WHERE tenant_id = ? AND starts_at = ? AND status = 'confirmed'""",
            (tenant_id, key),
        ).fetchone()
        return int(row[0])


def create_reservation(
    tenant_id: str,
    wa_id: str,
    customer_name: str,
    party_size: int,
    starts_at: datetime,
    notes: str | None = None,
    property_id: int | None = None,
    google_calendar_event_id: str | None = None,
) -> int:
    now = datetime.utcnow().isoformat()
    with get_connection() as conn:
        cur = conn.execute(
            """INSERT INTO reservations
               (tenant_id, wa_id, customer_name, party_size, starts_at, status, notes,
                property_id, google_calendar_event_id, created_at)
               VALUES (?, ?, ?, ?, ?, 'confirmed', ?, ?, ?, ?)""",
            (
                tenant_id,
                wa_id,
                customer_name,
                party_size,
                starts_at.isoformat(),
                notes,
                property_id,
                google_calendar_event_id,
                now,
            ),
        )
        return int(cur.lastrowid)


def set_google_event_id(reservation_id: int, tenant_id: str, event_id: str) -> None:
    with get_connection() as conn:
        conn.execute(
            """UPDATE reservations SET google_calendar_event_id = ?
               WHERE id = ? AND tenant_id = ?""",
            (event_id, reservation_id, tenant_id),
        )


def get_reservation(tenant_id: str, reservation_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM reservations WHERE id = ? AND tenant_id = ?",
            (reservation_id, tenant_id),
        ).fetchone()
    return dict(row) if row else None


def list_reservations(tenant_id: str, from_iso: str, to_iso: str) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """SELECT r.id, r.customer_name, r.party_size, r.starts_at, r.status, r.wa_id,
                      r.notes, r.created_at, r.property_id, p.code AS property_code, p.title AS property_title
               FROM reservations r
               LEFT JOIN properties p ON p.id = r.property_id
               WHERE r.tenant_id = ? AND r.starts_at >= ? AND r.starts_at < ? AND r.status = 'confirmed'
               ORDER BY r.starts_at""",
            (tenant_id, from_iso, to_iso),
        ).fetchall()
    return [dict(r) for r in rows]


def cancel_reservation(tenant_id: str, reservation_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute(
            """UPDATE reservations SET status = 'cancelled'
               WHERE id = ? AND tenant_id = ? AND status = 'confirmed'""",
            (reservation_id, tenant_id),
        )
        return cur.rowcount > 0
