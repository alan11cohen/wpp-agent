import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


@lru_cache
def get_settings():
    return Settings()


class Settings:
    whatsapp_access_token: str = os.getenv("WHATSAPP_ACCESS_TOKEN", "")
    whatsapp_phone_number_id: str = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
    whatsapp_verify_token: str = os.getenv("WHATSAPP_VERIFY_TOKEN", "")
    graph_api_version: str = os.getenv("GRAPH_API_VERSION", "v21.0")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
    host: str = os.getenv("HOST", "0.0.0.0")
    port: int = int(os.getenv("PORT", "8000"))

    # Negocio / vertical: restaurant | real_estate
    business_vertical: str = os.getenv("BUSINESS_VERTICAL", "restaurant")
    business_name: str = os.getenv(
        "BUSINESS_NAME",
        os.getenv("RESTAURANT_NAME", "Mi Negocio"),
    )
    tenant_id: str = os.getenv("TENANT_ID", "default")
    admin_api_key: str = os.getenv("ADMIN_API_KEY", "")

    @property
    def restaurant_name(self) -> str:
        return self.business_name

    # RAG (SQLite — estable en Windows)
    rag_db_path: Path = Path(os.getenv("RAG_DB_PATH", "./data/rag.db"))
    upload_dir: Path = Path(os.getenv("UPLOAD_DIR", "./data/uploads"))
    rag_top_k: int = int(os.getenv("RAG_TOP_K", "5"))
    chunk_size: int = int(os.getenv("CHUNK_SIZE", "800"))
    chunk_overlap: int = int(os.getenv("CHUNK_OVERLAP", "150"))

    cors_origins: str = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    # Reservas / agenda
    timezone: str = os.getenv("TIMEZONE", "America/Argentina/Buenos_Aires")
    booking_max_covers_per_slot: int = int(os.getenv("BOOKING_MAX_COVERS_PER_SLOT", "24"))
    booking_slot_minutes: int = int(os.getenv("BOOKING_SLOT_MINUTES", "30"))
    booking_min_advance_hours: int = int(os.getenv("BOOKING_MIN_ADVANCE_HOURS", "2"))
    booking_session_ttl_minutes: int = int(os.getenv("BOOKING_SESSION_TTL_MINUTES", "45"))
    booking_lunch_start: str = os.getenv("BOOKING_LUNCH_START", "12:00")
    booking_lunch_end: str = os.getenv("BOOKING_LUNCH_END", "15:00")
    booking_dinner_start: str = os.getenv("BOOKING_DINNER_START", "20:00")
    booking_dinner_end: str = os.getenv("BOOKING_DINNER_END", "23:00")
    booking_closed_weekdays: str = os.getenv("BOOKING_CLOSED_WEEKDAYS", "6")
    visit_duration_minutes: int = int(os.getenv("VISIT_DURATION_MINUTES", "45"))

    # Google Calendar (OAuth)
    google_client_id: str = os.getenv("GOOGLE_CLIENT_ID", "")
    google_client_secret: str = os.getenv("GOOGLE_CLIENT_SECRET", "")
    google_redirect_uri: str = os.getenv(
        "GOOGLE_REDIRECT_URI",
        "http://localhost:8000/api/oauth/google/callback",
    )
    frontend_url: str = os.getenv("FRONTEND_URL", "http://localhost:5173")
