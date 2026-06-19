import json
import re
from dataclasses import dataclass, field
from datetime import datetime

from openai import OpenAI

from app.config import get_settings
from app.realestate.store import Property


@dataclass
class SearchCriteria:
    operation: str | None = None
    neighborhoods: list[str] = field(default_factory=list)
    min_bedrooms: int | None = None
    max_bedrooms: int | None = None
    min_price: float | None = None
    max_price: float | None = None
    has_garage: bool | None = None
    has_terrace: bool | None = None
    pets_allowed: bool | None = None
    property_type: str | None = None
    text_query: str | None = None


def _parse_price_token(token: str) -> float | None:
    t = token.lower().replace(".", "").replace(",", "")
    mult = 1
    if "k" in t or "mil" in t:
        mult = 1000
        t = re.sub(r"[^0-9]", "", t)
    else:
        t = re.sub(r"[^0-9]", "", t)
    if not t:
        return None
    return float(t) * mult


def extract_criteria_rules(text: str) -> SearchCriteria:
    lower = text.lower()
    c = SearchCriteria()

    if any(w in lower for w in ("alquiler", "alquilar", "renta", "rentar")):
        c.operation = "alquiler"
    elif any(w in lower for w in ("comprar", "compra", "venta", "vender")):
        c.operation = "venta"

    bed = re.search(r"(\d+)\s*(?:dorm|amb|habitaci)", lower)
    if bed:
        c.min_bedrooms = int(bed.group(1))
        c.max_bedrooms = int(bed.group(1))

    if "garage" in lower or "cochera" in lower:
        c.has_garage = True
    if "terraza" in lower or "balcón" in lower or "balcon" in lower:
        c.has_terrace = True
    if "mascota" in lower or "perro" in lower or "gato" in lower:
        c.pets_allowed = True

    price_match = re.search(
        r"(?:hasta|max|m[aá]ximo|menos de)\s*(?:usd\s*)?\$?\s*([\d.,k mil]+)",
        lower,
    )
    if price_match:
        c.max_price = _parse_price_token(price_match.group(1))

    neighborhoods = [
        "pocitos",
        "punta carretas",
        "carrasco",
        "centro",
        "cordon",
        "cordón",
        "parque rodo",
        "buceo",
        "malvín",
        "malvin",
        "carrasco norte",
        "pocitos nuevo",
        "palermo",
        "villa biarritz",
    ]
    for n in neighborhoods:
        if n in lower:
            c.neighborhoods.append(n.replace("ó", "o"))

    if "apartamento" in lower or "apto" in lower:
        c.property_type = "apartamento"
    elif "casa" in lower:
        c.property_type = "casa"
    elif "monoambiente" in lower:
        c.property_type = "monoambiente"
        c.min_bedrooms = 0
        c.max_bedrooms = 0

    return c


def extract_criteria_llm(text: str) -> SearchCriteria:
    settings = get_settings()
    client = OpenAI(api_key=settings.openai_api_key)
    response = client.chat.completions.create(
        model=settings.openai_model,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "system",
                "content": (
                    "Extraé criterios de búsqueda inmobiliaria del mensaje. "
                    "Respondé JSON con claves opcionales: "
                    "operation (venta|alquiler), neighborhoods (array strings), "
                    "min_bedrooms, max_bedrooms, min_price, max_price (números), "
                    "has_garage, has_terrace, pets_allowed (boolean), "
                    "property_type (apartamento|casa|monoambiente|ph), text_query. "
                    "Solo incluí lo que el usuario menciona."
                ),
            },
            {"role": "user", "content": text},
        ],
    )
    raw = response.choices[0].message.content or "{}"
    data = json.loads(raw)
    return SearchCriteria(
        operation=data.get("operation"),
        neighborhoods=data.get("neighborhoods") or [],
        min_bedrooms=data.get("min_bedrooms"),
        max_bedrooms=data.get("max_bedrooms"),
        min_price=data.get("min_price"),
        max_price=data.get("max_price"),
        has_garage=data.get("has_garage"),
        has_terrace=data.get("has_terrace"),
        pets_allowed=data.get("pets_allowed"),
        property_type=data.get("property_type"),
        text_query=data.get("text_query"),
    )


def extract_criteria(text: str) -> SearchCriteria:
    rules = extract_criteria_rules(text)
    settings = get_settings()
    if not settings.openai_api_key:
        return rules
    try:
        llm = extract_criteria_llm(text)
        return SearchCriteria(
            operation=rules.operation,
            neighborhoods=llm.neighborhoods or rules.neighborhoods,
            min_bedrooms=llm.min_bedrooms if llm.min_bedrooms is not None else rules.min_bedrooms,
            max_bedrooms=llm.max_bedrooms if llm.max_bedrooms is not None else rules.max_bedrooms,
            min_price=llm.min_price if llm.min_price is not None else rules.min_price,
            max_price=llm.max_price if llm.max_price is not None else rules.max_price,
            has_garage=llm.has_garage if llm.has_garage is not None else rules.has_garage,
            has_terrace=llm.has_terrace if llm.has_terrace is not None else rules.has_terrace,
            pets_allowed=llm.pets_allowed if llm.pets_allowed is not None else rules.pets_allowed,
            property_type=llm.property_type or rules.property_type,
            text_query=llm.text_query or rules.text_query,
        )
    except Exception:
        return rules


def format_property_short(p: Property) -> str:
    extras = []
    if p.has_garage:
        extras.append("garage")
    if p.has_terrace:
        extras.append("terraza")
    if p.pets_allowed:
        extras.append("mascotas")
    extra = f" ({', '.join(extras)})" if extras else ""
    exp = f" + exp. ${p.expenses:.0f}" if p.expenses else ""
    beds = "mono" if p.bedrooms == 0 else f"{p.bedrooms} dorm"
    return (
        f"*{p.code}* — {p.title}\n"
        f"  {p.neighborhood}, {p.city} | {p.operation} | "
        f"{p.currency} {p.price:,.0f}{exp}\n"
        f"  {beds}, {p.bathrooms} baño, {p.area_m2:.0f} m²{extra}"
    )


def format_property_detail(p: Property) -> str:
    return (
        f"*{p.code}* — {p.title}\n"
        f"{p.neighborhood}, {p.city} ({p.address_hint or 'zona publicada'})\n"
        f"{p.operation.upper()} — {p.currency} {p.price:,.0f}"
        + (f" + exp. ${p.expenses:.0f}/mes" if p.expenses else "")
        + f"\n{p.bedrooms} dorm | {p.bathrooms} baños | {p.area_m2:.0f} m²\n"
        f"{p.description[:400]}{'…' if len(p.description) > 400 else ''}\n\n"
        f"Para visitar escribí: *visitar {p.code}*"
    )


def format_recommendations(properties: list[Property], total_hint: int | None = None) -> str:
    if not properties:
        return (
            "No encontré propiedades con esos criterios. "
            "Probá ampliar zona, presupuesto o dormitorios."
        )
    lines = ["Te recomiendo estas opciones:\n"]
    for p in properties:
        lines.append(format_property_short(p))
        lines.append("")
    if total_hint and total_hint > len(properties):
        lines.append(f"_Hay {total_hint} coincidencias; mostrando top {len(properties)}._")
    lines.append(
        "Pedí detalle con el código (ej: *info PROP-042*) o agendá: *visitar PROP-042*"
    )
    return "\n".join(lines)
