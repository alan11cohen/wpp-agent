import asyncio

from openai import OpenAI

from app.config import get_settings
from app.rag.query import answer_with_rag
from app.rag.store import has_documents


async def generate_reply(
    user_message: str,
    sender_name: str | None = None,
    tenant_id: str | None = None,
) -> str:
    """Respuesta para WhatsApp: RAG del restaurante si hay documentos indexados."""
    settings = get_settings()
    tenant = tenant_id or settings.tenant_id

    if settings.openai_api_key and has_documents(tenant):
        return await asyncio.to_thread(
            answer_with_rag,
            tenant,
            user_message,
            sender_name,
        )

    return await _fallback_reply(user_message, sender_name)


async def _fallback_reply(user_message: str, sender_name: str | None) -> str:
    settings = get_settings()
    text = user_message.strip()

    if not text:
        return "No recibí ningún mensaje. ¿Podés repetirlo?"

    if not settings.openai_api_key:
        return f"[modo desarrollo] Recibí: {text}"

    name_hint = f" El comensal se llama {sender_name}." if sender_name else ""
    client = OpenAI(api_key=settings.openai_api_key)

    response = client.chat.completions.create(
        model=settings.openai_model,
        messages=[
            {
                "role": "system",
                "content": (
                    f"Sos el asistente de WhatsApp de {settings.restaurant_name}. "
                    "Respondé en español, breve y amable. "
                    "Todavía no hay menú cargado: no inventes platos ni precios."
                    + name_hint
                ),
            },
            {"role": "user", "content": text},
        ],
        max_tokens=500,
    )
    return response.choices[0].message.content or "No pude generar una respuesta."
