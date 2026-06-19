import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.documents import router as documents_router
from app.google_oauth import router as google_oauth_router
from app.realestate_api import router as realestate_router
from app.reservations_api import router as reservations_router
from app.whatsapp import router as whatsapp_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

app = FastAPI(
    title="ChatBot WhatsApp — Restaurantes",
    description="Webhook Meta + RAG sobre menú PDF para restaurantes",
)

_settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(whatsapp_router)
app.include_router(documents_router)
app.include_router(realestate_router)
app.include_router(google_oauth_router)
app.include_router(reservations_router)


@app.get("/health")
async def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=True)
