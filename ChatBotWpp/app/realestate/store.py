from dataclasses import dataclass

from app.db import get_connection


@dataclass
class Property:
    id: int
    tenant_id: str
    code: str
    title: str
    property_type: str
    operation: str
    neighborhood: str
    city: str
    price: float
    currency: str
    expenses: float | None
    bedrooms: int
    bathrooms: int
    area_m2: float
    has_garage: bool
    has_terrace: bool
    pets_allowed: bool
    status: str
    description: str
    address_hint: str | None


def _row_to_property(row) -> Property:
    return Property(
        id=row["id"],
        tenant_id=row["tenant_id"],
        code=row["code"],
        title=row["title"],
        property_type=row["property_type"],
        operation=row["operation"],
        neighborhood=row["neighborhood"],
        city=row["city"],
        price=row["price"],
        currency=row["currency"],
        expenses=row["expenses"],
        bedrooms=row["bedrooms"],
        bathrooms=row["bathrooms"],
        area_m2=row["area_m2"],
        has_garage=bool(row["has_garage"]),
        has_terrace=bool(row["has_terrace"]),
        pets_allowed=bool(row["pets_allowed"]),
        status=row["status"],
        description=row["description"],
        address_hint=row["address_hint"],
    )


def count_properties(tenant_id: str) -> int:
    with get_connection() as conn:
        return conn.execute(
            "SELECT COUNT(*) FROM properties WHERE tenant_id = ? AND status = 'available'",
            (tenant_id,),
        ).fetchone()[0]


def get_by_code(tenant_id: str, code: str) -> Property | None:
    normalized = code.strip().lstrip("#").upper()
    if normalized.startswith("PROP-"):
        normalized = normalized[5:]
    with get_connection() as conn:
        row = conn.execute(
            """SELECT * FROM properties
               WHERE tenant_id = ? AND (code = ? OR code = ?) AND status = 'available'""",
            (tenant_id, normalized, f"PROP-{normalized}"),
        ).fetchone()
    return _row_to_property(row) if row else None


def get_by_id(tenant_id: str, property_id: int) -> Property | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM properties WHERE tenant_id = ? AND id = ?",
            (tenant_id, property_id),
        ).fetchone()
    return _row_to_property(row) if row else None


def get_by_ids(tenant_id: str, ids: list[int]) -> list[Property]:
    if not ids:
        return []
    placeholders = ",".join("?" * len(ids))
    with get_connection() as conn:
        rows = conn.execute(
            f"SELECT * FROM properties WHERE tenant_id = ? AND id IN ({placeholders})",
            [tenant_id, *ids],
        ).fetchall()
    return [_row_to_property(r) for r in rows]


def list_properties(
    tenant_id: str,
    *,
    limit: int = 20,
    offset: int = 0,
    operation: str | None = None,
) -> list[Property]:
    query = "SELECT * FROM properties WHERE tenant_id = ? AND status = 'available'"
    params: list = [tenant_id]
    if operation:
        query += " AND operation = ?"
        params.append(operation)
    query += " ORDER BY code LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [_row_to_property(r) for r in rows]


def search_properties(
    tenant_id: str,
    *,
    operation: str | None = None,
    neighborhoods: list[str] | None = None,
    min_bedrooms: int | None = None,
    max_bedrooms: int | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    has_garage: bool | None = None,
    has_terrace: bool | None = None,
    pets_allowed: bool | None = None,
    property_type: str | None = None,
    text_query: str | None = None,
    limit: int = 5,
) -> list[Property]:
    query = "SELECT * FROM properties WHERE tenant_id = ? AND status = 'available'"
    params: list = [tenant_id]

    if operation:
        query += " AND operation = ?"
        params.append(operation)
    if min_bedrooms is not None:
        query += " AND bedrooms >= ?"
        params.append(min_bedrooms)
    if max_bedrooms is not None:
        query += " AND bedrooms <= ?"
        params.append(max_bedrooms)
    if min_price is not None:
        query += " AND price >= ?"
        params.append(min_price)
    if max_price is not None:
        query += " AND price <= ?"
        params.append(max_price)
    if has_garage:
        query += " AND has_garage = 1"
    if has_terrace:
        query += " AND has_terrace = 1"
    if pets_allowed:
        query += " AND pets_allowed = 1"
    if property_type:
        query += " AND property_type = ?"
        params.append(property_type)
    if neighborhoods:
        clauses = " OR ".join("LOWER(neighborhood) LIKE ?" for _ in neighborhoods)
        query += f" AND ({clauses})"
        params.extend(f"%{n.lower()}%" for n in neighborhoods)
    if text_query:
        q = f"%{text_query.lower()}%"
        query += """ AND (
            LOWER(title) LIKE ? OR LOWER(description) LIKE ?
            OR LOWER(neighborhood) LIKE ? OR LOWER(address_hint) LIKE ?
        )"""
        params.extend([q, q, q, q])

    query += " ORDER BY price ASC LIMIT ?"
    params.append(limit)
    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [_row_to_property(r) for r in rows]
