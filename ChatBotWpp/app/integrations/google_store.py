from datetime import datetime

from app.db import get_connection


def is_google_connected(tenant_id: str) -> bool:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT google_refresh_token FROM tenant_integrations WHERE tenant_id = ?",
            (tenant_id,),
        ).fetchone()
    return bool(row and row["google_refresh_token"])


def get_google_integration(tenant_id: str) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            """SELECT tenant_id, google_refresh_token, google_calendar_id, updated_at
               FROM tenant_integrations WHERE tenant_id = ?""",
            (tenant_id,),
        ).fetchone()
    return dict(row) if row and row["google_refresh_token"] else None


def save_google_integration(
    tenant_id: str,
    refresh_token: str,
    calendar_id: str = "primary",
) -> None:
    now = datetime.utcnow().isoformat()
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO tenant_integrations
               (tenant_id, google_refresh_token, google_calendar_id, updated_at)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(tenant_id) DO UPDATE SET
                 google_refresh_token=excluded.google_refresh_token,
                 google_calendar_id=excluded.google_calendar_id,
                 updated_at=excluded.updated_at""",
            (tenant_id, refresh_token, calendar_id, now),
        )


def clear_google_integration(tenant_id: str) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM tenant_integrations WHERE tenant_id = ?", (tenant_id,))
        conn.execute("DELETE FROM google_oauth_pending WHERE tenant_id = ?", (tenant_id,))


def save_pkce_verifier(tenant_id: str, code_verifier: str) -> None:
    now = datetime.utcnow().isoformat()
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO google_oauth_pending (tenant_id, code_verifier, created_at)
               VALUES (?, ?, ?)
               ON CONFLICT(tenant_id) DO UPDATE SET
                 code_verifier=excluded.code_verifier,
                 created_at=excluded.created_at""",
            (tenant_id, code_verifier, now),
        )


def pop_pkce_verifier(tenant_id: str) -> str | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT code_verifier FROM google_oauth_pending WHERE tenant_id = ?",
            (tenant_id,),
        ).fetchone()
        conn.execute("DELETE FROM google_oauth_pending WHERE tenant_id = ?", (tenant_id,))
    return row["code_verifier"] if row else None
