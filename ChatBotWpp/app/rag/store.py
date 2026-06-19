"""Almacén vectorial en SQLite."""

import json
import math

from app.db import get_connection


def has_documents(tenant_id: str) -> bool:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM chunks WHERE tenant_id = ? LIMIT 1",
            (tenant_id,),
        ).fetchone()
        return row is not None


def delete_document_chunks(tenant_id: str, document_id: str) -> None:
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM chunks WHERE tenant_id = ? AND document_id = ?",
            (tenant_id, document_id),
        )


def add_chunks(
    tenant_id: str,
    document_id: str,
    filename: str,
    chunks: list[str],
    embeddings: list[list[float]],
) -> None:
    with get_connection() as conn:
        rows = [
            (
                f"{document_id}_{i}",
                tenant_id,
                document_id,
                filename,
                i,
                chunk,
                json.dumps(embedding),
            )
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings))
        ]
        conn.executemany(
            """INSERT OR REPLACE INTO chunks
               (id, tenant_id, document_id, filename, chunk_index, content, embedding)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            rows,
        )


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def search_similar(tenant_id: str, query_embedding: list[float], top_k: int) -> list[str]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT content, embedding FROM chunks WHERE tenant_id = ?",
            (tenant_id,),
        ).fetchall()

    if not rows:
        return []

    scored: list[tuple[float, str]] = []
    for row in rows:
        emb = json.loads(row["embedding"])
        score = _cosine_similarity(query_embedding, emb)
        scored.append((score, row["content"]))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [text.strip() for _, text in scored[:top_k] if text.strip()]


def knowledge_stats(tenant_id: str) -> dict:
    with get_connection() as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM chunks WHERE tenant_id = ?",
            (tenant_id,),
        ).fetchone()[0]
        if count == 0:
            return {"tenant_id": tenant_id, "chunks": 0, "documents": []}

        doc_rows = conn.execute(
            """SELECT DISTINCT document_id, filename FROM chunks
               WHERE tenant_id = ? ORDER BY filename""",
            (tenant_id,),
        ).fetchall()

    return {
        "tenant_id": tenant_id,
        "chunks": count,
        "documents": [
            {"document_id": r["document_id"], "filename": r["filename"]}
            for r in doc_rows
        ],
    }
