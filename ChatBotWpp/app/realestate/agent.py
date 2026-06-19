import re

from app.config import get_settings
from app.realestate.search import property_info, recommend_from_message, resolve_property_code
from app.realestate.visit_flow import handle_visit_message


def handle_realestate_message(
    wa_id: str,
    tenant_id: str,
    text: str,
    sender_name: str | None,
) -> str:
    settings = get_settings()
    stripped = text.strip()
    lower = stripped.lower()

    visit_reply = handle_visit_message(wa_id, tenant_id, text, sender_name)
    if visit_reply is not None:
        return visit_reply

    if re.search(r"\b(info|detalle|ficha|prop[-\s]?\d+)", lower) or lower.startswith(
        ("prop-", "prop ")
    ):
        prop = resolve_property_code(tenant_id, stripped)
        if prop:
            return property_info(tenant_id, prop.code)
        code_match = re.search(r"prop[-\s]?(\d{1,3})", lower)
        if code_match:
            return property_info(tenant_id, f"PROP-{int(code_match.group(1)):03d}")

    if any(
        w in lower
        for w in (
            "busco",
            "buscar",
            "necesito",
            "quiero",
            "tienen",
            "hay",
            "opciones",
            "recomend",
            "alquiler",
            "venta",
            "dorm",
            "amb",
            "garage",
            "pocitos",
            "carrasco",
            "centro",
            "propiedad",
            "departamento",
            "apartamento",
            "casa",
        )
    ):
        return recommend_from_message(wa_id, tenant_id, stripped)

    if lower in ("hola", "hi", "buenas", "buen dia", "buen día", "help", "ayuda"):
        return (
            f"Hola{(' ' + sender_name) if sender_name else ''}. "
            f"Soy el asistente de *{settings.business_name}*.\n\n"
            "Podés:\n"
            "• Buscar: _Busco 2 dorm en Pocitos hasta 180000 USD_\n"
            "• Detalle: _info PROP-042_\n"
            "• Visita: _visitar PROP-042_\n\n"
            f"Tenemos propiedades en venta y alquiler."
        )

    return recommend_from_message(wa_id, tenant_id, stripped)
