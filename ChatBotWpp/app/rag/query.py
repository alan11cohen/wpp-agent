from openai import OpenAI

from app.config import get_settings
from app.rag.prompts import NO_CONTEXT_FALLBACK, RESTAURANT_SYSTEM
from app.rag.store import has_documents, search_similar


def _embed_query(client: OpenAI, text: str) -> list[float]:
    settings = get_settings()
    response = client.embeddings.create(
        model=settings.embedding_model,
        input=[text],
    )
    return response.data[0].embedding


def retrieve_context(tenant_id: str, question: str, top_k: int) -> str:
    settings = get_settings()
    client = OpenAI(api_key=settings.openai_api_key)
    embedding = _embed_query(client, question)
    parts = search_similar(tenant_id, embedding, top_k)
    return "\n\n---\n\n".join(parts)


def answer_with_rag(
    tenant_id: str,
    question: str,
    sender_name: str | None = None,
) -> str:
    settings = get_settings()
    text = question.strip()
    if not text:
        return "No recibí ningún mensaje. ¿Podés repetirlo?"

    if not settings.openai_api_key:
        return f"[modo desarrollo] Recibí: {text}"

    name_hint = f" El comensal se llama {sender_name}." if sender_name else ""
    client = OpenAI(api_key=settings.openai_api_key)

    if not has_documents(tenant_id):
        system = NO_CONTEXT_FALLBACK.format(
            restaurant_name=settings.restaurant_name,
            name_hint=name_hint,
        )
        messages = [{"role": "system", "content": system}, {"role": "user", "content": text}]
    else:
        context = retrieve_context(tenant_id, text, settings.rag_top_k)
        system = RESTAURANT_SYSTEM.format(
            restaurant_name=settings.restaurant_name,
            name_hint=name_hint,
        )
        user_content = f"""Contexto del restaurante (menú e información cargada):

{context}

---

Pregunta del comensal: {text}"""
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user_content},
        ]

    response = client.chat.completions.create(
        model=settings.openai_model,
        messages=messages,
        max_tokens=500,
        temperature=0.3,
    )
    return response.choices[0].message.content or "No pude generar una respuesta."
