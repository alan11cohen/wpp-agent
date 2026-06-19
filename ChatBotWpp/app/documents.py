import asyncio
import logging
import shutil
from pathlib import Path

from fastapi import APIRouter, File, Header, HTTPException, UploadFile

from app.config import get_settings
from app.rag.ingest import ingest_pdf
from app.rag.store import knowledge_stats
from app.integrations.google_calendar import google_configured
from app.integrations.google_store import is_google_connected
from app.realestate.store import count_properties

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/restaurant", tags=["restaurant"])


def _check_admin(api_key: str | None) -> None:
    settings = get_settings()
    if not settings.admin_api_key:
        return
    if api_key != settings.admin_api_key:
        raise HTTPException(status_code=401, detail="API key inválida")


@router.get("/info")
async def get_restaurant_info():
    """Datos públicos del restaurante (sin secretos)."""
    settings = get_settings()
    stats = await asyncio.to_thread(knowledge_stats, settings.tenant_id)
    return {
        "business_vertical": settings.business_vertical,
        "business_name": settings.business_name,
        "restaurant_name": settings.business_name,
        "tenant_id": settings.tenant_id,
        "auth_required": bool(settings.admin_api_key),
        "chunks": stats["chunks"],
        "documents": stats["documents"],
        "properties_available": count_properties(settings.tenant_id),
        "google_calendar_configured": google_configured(),
        "google_calendar_connected": is_google_connected(settings.tenant_id),
    }


@router.get("/knowledge")
async def get_knowledge(x_api_key: str | None = Header(None, alias="X-API-Key")):
    """Estado de la base de conocimiento del restaurante (chunks y PDFs)."""
    _check_admin(x_api_key)
    settings = get_settings()
    return await asyncio.to_thread(knowledge_stats, settings.tenant_id)


@router.post("/documents")
async def upload_document(
    file: UploadFile = File(...),
    x_api_key: str | None = Header(None, alias="X-API-Key"),
):
    """Sube un PDF (menú, carta, promos) e indexa para RAG en WhatsApp."""
    _check_admin(x_api_key)
    settings = get_settings()

    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Solo se aceptan archivos PDF")

    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    dest = settings.upload_dir / file.filename

    try:
        with dest.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        result = await asyncio.to_thread(
            ingest_pdf,
            settings.tenant_id,
            dest,
            file.filename,
        )
        return {"status": "indexed", **result}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Error en ingesta de %s", file.filename)
        raise HTTPException(status_code=500, detail="Error procesando el PDF") from exc
    finally:
        await file.close()
