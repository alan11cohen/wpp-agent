import asyncio

from fastapi import APIRouter, Header, HTTPException, Query

from app.config import get_settings
from app.documents import _check_admin
from app.realestate.criteria import format_property_short
from app.realestate.store import count_properties, get_by_code, list_properties

router = APIRouter(prefix="/api/realestate", tags=["realestate"])


@router.get("/stats")
async def property_stats():
    settings = get_settings()
    return {
        "tenant_id": settings.tenant_id,
        "business_name": settings.business_name,
        "available": count_properties(settings.tenant_id),
    }


@router.get("/properties")
async def get_properties(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    operation: str | None = None,
    x_api_key: str | None = Header(None, alias="X-API-Key"),
):
    _check_admin(x_api_key)
    settings = get_settings()
    props = await asyncio.to_thread(
        list_properties,
        settings.tenant_id,
        limit=limit,
        offset=offset,
        operation=operation,
    )
    return {
        "total_available": count_properties(settings.tenant_id),
        "limit": limit,
        "offset": offset,
        "properties": [
            {
                "id": p.id,
                "code": p.code,
                "title": p.title,
                "operation": p.operation,
                "neighborhood": p.neighborhood,
                "city": p.city,
                "price": p.price,
                "currency": p.currency,
                "bedrooms": p.bedrooms,
                "area_m2": p.area_m2,
                "summary": format_property_short(p),
            }
            for p in props
        ],
    }


@router.get("/properties/{code}")
async def get_property(code: str, x_api_key: str | None = Header(None, alias="X-API-Key")):
    _check_admin(x_api_key)
    settings = get_settings()
    prop = await asyncio.to_thread(get_by_code, settings.tenant_id, code)
    if not prop:
        raise HTTPException(status_code=404, detail="Propiedad no encontrada")
    return {
        "id": prop.id,
        "code": prop.code,
        "title": prop.title,
        "property_type": prop.property_type,
        "operation": prop.operation,
        "neighborhood": prop.neighborhood,
        "city": prop.city,
        "price": prop.price,
        "currency": prop.currency,
        "expenses": prop.expenses,
        "bedrooms": prop.bedrooms,
        "bathrooms": prop.bathrooms,
        "area_m2": prop.area_m2,
        "has_garage": prop.has_garage,
        "has_terrace": prop.has_terrace,
        "pets_allowed": prop.pets_allowed,
        "description": prop.description,
        "address_hint": prop.address_hint,
    }
