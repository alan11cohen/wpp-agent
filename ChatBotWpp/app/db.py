"""SQLite compartido: RAG, reservas, propiedades."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from app.config import get_settings

CHUNKS_SCHEMA = """
CREATE TABLE IF NOT EXISTS chunks (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    document_id TEXT NOT NULL,
    filename TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    embedding TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chunks_tenant ON chunks(tenant_id);
CREATE INDEX IF NOT EXISTS idx_chunks_document ON chunks(tenant_id, document_id);
"""

BOOKING_SCHEMA = """
CREATE TABLE IF NOT EXISTS booking_sessions (
    wa_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    state TEXT NOT NULL,
    draft_date TEXT,
    draft_time TEXT,
    party_size INTEGER,
    customer_name TEXT,
    property_id INTEGER,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (wa_id, tenant_id)
);
CREATE TABLE IF NOT EXISTS reservations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id TEXT NOT NULL,
    wa_id TEXT NOT NULL,
    customer_name TEXT NOT NULL,
    party_size INTEGER NOT NULL,
    starts_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'confirmed',
    notes TEXT,
    property_id INTEGER,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_reservations_tenant_starts
    ON reservations(tenant_id, starts_at);
CREATE INDEX IF NOT EXISTS idx_reservations_status
    ON reservations(tenant_id, status, starts_at);
"""

PROPERTIES_SCHEMA = """
CREATE TABLE IF NOT EXISTS properties (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id TEXT NOT NULL,
    code TEXT NOT NULL,
    title TEXT NOT NULL,
    property_type TEXT NOT NULL,
    operation TEXT NOT NULL,
    neighborhood TEXT NOT NULL,
    city TEXT NOT NULL,
    price REAL NOT NULL,
    currency TEXT NOT NULL DEFAULT 'USD',
    expenses REAL,
    bedrooms INTEGER NOT NULL,
    bathrooms INTEGER NOT NULL,
    area_m2 REAL NOT NULL,
    has_garage INTEGER NOT NULL DEFAULT 0,
    has_terrace INTEGER NOT NULL DEFAULT 0,
    pets_allowed INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'available',
    description TEXT NOT NULL,
    address_hint TEXT,
    UNIQUE(tenant_id, code)
);
CREATE INDEX IF NOT EXISTS idx_properties_tenant ON properties(tenant_id);
CREATE INDEX IF NOT EXISTS idx_properties_search
    ON properties(tenant_id, operation, status, neighborhood, bedrooms, price);
"""

CHAT_CONTEXT_SCHEMA = """
CREATE TABLE IF NOT EXISTS chat_context (
    wa_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    last_property_ids TEXT,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (wa_id, tenant_id)
);
"""

INTEGRATIONS_SCHEMA = """
CREATE TABLE IF NOT EXISTS tenant_integrations (
    tenant_id TEXT PRIMARY KEY,
    google_refresh_token TEXT,
    google_calendar_id TEXT DEFAULT 'primary',
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS google_oauth_pending (
    tenant_id TEXT PRIMARY KEY,
    code_verifier TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def db_path() -> Path:
    settings = get_settings()
    settings.rag_db_path.parent.mkdir(parents=True, exist_ok=True)
    return settings.rag_db_path


def _migrate_columns(conn: sqlite3.Connection) -> None:
    session_cols = {r[1] for r in conn.execute("PRAGMA table_info(booking_sessions)").fetchall()}
    if "property_id" not in session_cols:
        conn.execute("ALTER TABLE booking_sessions ADD COLUMN property_id INTEGER")

    res_cols = {r[1] for r in conn.execute("PRAGMA table_info(reservations)").fetchall()}
    if "property_id" not in res_cols:
        conn.execute("ALTER TABLE reservations ADD COLUMN property_id INTEGER")
    if "google_calendar_event_id" not in res_cols:
        conn.execute("ALTER TABLE reservations ADD COLUMN google_calendar_event_id TEXT")


@contextmanager
def get_connection():
    conn = sqlite3.connect(str(db_path()), timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(
            CHUNKS_SCHEMA
            + BOOKING_SCHEMA
            + PROPERTIES_SCHEMA
            + CHAT_CONTEXT_SCHEMA
            + INTEGRATIONS_SCHEMA
        )
        _migrate_columns(conn)
        yield conn
        conn.commit()
    finally:
        conn.close()
