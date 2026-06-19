import json
from datetime import datetime

from app.db import get_connection
from app.realestate.criteria import SearchCriteria, extract_criteria, format_property_detail, format_recommendations
from app.realestate.store import Property, count_properties, get_by_code, get_by_id, search_properties


def save_last_results(wa_id: str, tenant_id: str, property_ids: list[int]) -> None:
    now = datetime.utcnow().isoformat()
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO chat_context (wa_id, tenant_id, last_property_ids, updated_at)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(wa_id, tenant_id) DO UPDATE SET
                 last_property_ids=excluded.last_property_ids,
                 updated_at=excluded.updated_at""",
            (wa_id, tenant_id, json.dumps(property_ids), now),
        )


def get_last_results(wa_id: str, tenant_id: str) -> list[int]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT last_property_ids FROM chat_context WHERE wa_id = ? AND tenant_id = ?",
            (wa_id, tenant_id),
        ).fetchone()
    if not row or not row["last_property_ids"]:
        return []
    return json.loads(row["last_property_ids"])


def run_search(tenant_id: str, criteria: SearchCriteria, limit: int = 5) -> list[Property]:
    results = search_properties(
        tenant_id,
        operation=criteria.operation,
        neighborhoods=criteria.neighborhoods or None,
        min_bedrooms=criteria.min_bedrooms,
        max_bedrooms=criteria.max_bedrooms,
        min_price=criteria.min_price,
        max_price=criteria.max_price,
        has_garage=criteria.has_garage,
        has_terrace=criteria.has_terrace,
        pets_allowed=criteria.pets_allowed,
        property_type=criteria.property_type,
        text_query=criteria.text_query,
        limit=limit,
    )
    if results:
        return results

    relaxed = SearchCriteria(
        neighborhoods=criteria.neighborhoods,
        min_bedrooms=criteria.min_bedrooms,
        max_price=criteria.max_price,
    )
    results = search_properties(
        tenant_id,
        neighborhoods=relaxed.neighborhoods or None,
        min_bedrooms=relaxed.min_bedrooms,
        max_price=relaxed.max_price,
        limit=limit,
    )
    if results:
        return results

    return search_properties(
        tenant_id,
        neighborhoods=criteria.neighborhoods or None,
        min_bedrooms=criteria.min_bedrooms,
        limit=limit,
    )


def recommend_from_message(wa_id: str, tenant_id: str, message: str) -> str:
    if count_properties(tenant_id) == 0:
        return (
            "Todavía no hay propiedades cargadas. "
            "El administrador debe ejecutar el seeder: "
            "python scripts/seed_properties.py"
        )

    criteria = extract_criteria(message)
    results = run_search(tenant_id, criteria, limit=5)
    save_last_results(wa_id, tenant_id, [p.id for p in results])
    return format_recommendations(results)


def property_info(tenant_id: str, code: str) -> str:
    prop = get_by_code(tenant_id, code)
    if not prop:
        return f"No encontré la propiedad *{code}*. Verificá el código (ej: PROP-042)."
    return format_property_detail(prop)


def resolve_property_code(tenant_id: str, text: str) -> Property | None:
    import re

    match = re.search(r"(?:prop[-\s]?)?(\d{1,3})", text.lower())
    if match:
        code = f"PROP-{int(match.group(1)):03d}"
        return get_by_code(tenant_id, code)
    return None
