import logging
import uuid
from pathlib import Path

from openai import OpenAI
from pypdf import PdfReader

from app.config import get_settings
from app.rag.store import add_chunks, delete_document_chunks

logger = logging.getLogger(__name__)


def _chunk_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    text = " ".join(text.split())
    if not text:
        return []

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = end - overlap
    return chunks


def _embed_texts(client: OpenAI, texts: list[str]) -> list[list[float]]:
    settings = get_settings()
    response = client.embeddings.create(
        model=settings.embedding_model,
        input=texts,
    )
    return [item.embedding for item in response.data]


def extract_pdf_text(path: Path) -> str:
    reader = PdfReader(str(path))
    parts = []
    for page in reader.pages:
        parts.append(page.extract_text() or "")
    return "\n".join(parts).strip()


def ingest_pdf(
    tenant_id: str,
    file_path: Path,
    filename: str,
    *,
    replace_document_id: str | None = None,
) -> dict:
    """Extrae texto del PDF, genera chunks y los guarda en SQLite."""
    settings = get_settings()
    if not settings.openai_api_key:
        raise ValueError("OPENAI_API_KEY requerida para ingesta y RAG")

    text = extract_pdf_text(file_path)
    if not text:
        raise ValueError("No se pudo extraer texto del PDF (¿escaneado sin OCR?)")

    chunks = _chunk_text(text, settings.chunk_size, settings.chunk_overlap)
    if not chunks:
        raise ValueError("El PDF no produjo fragmentos de texto")

    document_id = replace_document_id or str(uuid.uuid4())
    if replace_document_id:
        delete_document_chunks(tenant_id, document_id)

    client = OpenAI(api_key=settings.openai_api_key)

    batch_size = 50
    for i in range(0, len(chunks), batch_size):
        batch = chunks[i : i + batch_size]
        embeddings = _embed_texts(client, batch)
        add_chunks(tenant_id, document_id, filename, batch, embeddings)

    logger.info(
        "Ingesta OK tenant=%s doc=%s chunks=%d file=%s",
        tenant_id,
        document_id,
        len(chunks),
        filename,
    )
    return {
        "tenant_id": tenant_id,
        "document_id": document_id,
        "filename": filename,
        "chunks": len(chunks),
        "characters": len(text),
    }
