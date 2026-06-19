import logging
from typing import Any

import httpx
from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request, Response

import asyncio

from app.agent import generate_reply
from app.booking.flow import handle_booking_message
from app.config import get_settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/webhook", tags=["whatsapp"])


@router.get("")
async def verify_webhook(
    hub_mode: str | None = Query(None, alias="hub.mode"),
    hub_verify_token: str | None = Query(None, alias="hub.verify_token"),
    hub_challenge: str | None = Query(None, alias="hub.challenge"),
):
    """Verificación que Meta hace al configurar el webhook (GET)."""
    settings = get_settings()

    if hub_mode == "subscribe" and hub_verify_token == settings.whatsapp_verify_token:
        return Response(content=hub_challenge or "", media_type="text/plain")

    raise HTTPException(status_code=403, detail="Token de verificación inválido")


@router.post("")
async def receive_webhook(request: Request, background_tasks: BackgroundTasks):
    """Recibe notificaciones de Meta. Responde 200 de inmediato."""
    body = await request.json()
    background_tasks.add_task(process_webhook_payload, body)
    return {"status": "ok"}


async def process_webhook_payload(body: dict[str, Any]) -> None:
    if body.get("object") != "whatsapp_business_account":
        return

    for entry in body.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            contacts = {c["wa_id"]: c.get("profile", {}).get("name") for c in value.get("contacts", [])}

            for message in value.get("messages", []):
                await handle_incoming_message(message, contacts)


async def handle_incoming_message(message: dict[str, Any], contacts: dict[str, str | None]) -> None:
    msg_type = message.get("type")
    if msg_type != "text":
        logger.info("Mensaje ignorado (tipo %s)", msg_type)
        return

    wa_id = message.get("from")
    text_body = message.get("text", {}).get("body", "")
    sender_name = contacts.get(wa_id) if wa_id else None

    logger.info("Mensaje de %s (%s): %s", wa_id, sender_name, text_body)

    try:
        settings = get_settings()

        if settings.business_vertical == "real_estate":
            from app.realestate.agent import handle_realestate_message

            reply = await asyncio.to_thread(
                handle_realestate_message,
                wa_id,
                settings.tenant_id,
                text_body,
                sender_name,
            )
        else:
            reply = await asyncio.to_thread(
                handle_booking_message,
                wa_id,
                settings.tenant_id,
                text_body,
                sender_name,
            )
            if reply is None:
                reply = await generate_reply(text_body, sender_name)
        await send_text_message(wa_id, reply)
    except Exception:
        logger.exception("Error procesando mensaje de %s", wa_id)


async def send_text_message(to: str, text: str) -> None:
    settings = get_settings()

    if not settings.whatsapp_access_token or not settings.whatsapp_phone_number_id:
        logger.error("Faltan WHATSAPP_ACCESS_TOKEN o WHATSAPP_PHONE_NUMBER_ID")
        return

    url = (
        f"https://graph.facebook.com/{settings.graph_api_version}/"
        f"{settings.whatsapp_phone_number_id}/messages"
    )
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": text},
    }
    headers = {
        "Authorization": f"Bearer {settings.whatsapp_access_token}",
        "Content-Type": "application/json",
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        logger.info("Respuesta enviada a %s", to)
