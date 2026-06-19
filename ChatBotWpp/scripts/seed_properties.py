"""Carga 100 propiedades de demo para inmobiliaria."""

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings
from app.db import get_connection

NEIGHBORHOODS = [
    ("Pocitos", "Montevideo"),
    ("Punta Carretas", "Montevideo"),
    ("Carrasco", "Montevideo"),
    ("Centro", "Montevideo"),
    ("Cordón", "Montevideo"),
    ("Parque Rodó", "Montevideo"),
    ("Buceo", "Montevideo"),
    ("Malvín", "Montevideo"),
    ("Pocitos Nuevo", "Montevideo"),
    ("Villa Biarritz", "Montevideo"),
    ("Palermo", "Montevideo"),
    ("Carrasco Norte", "Montevideo"),
    ("La Blanqueada", "Montevideo"),
    ("Tres Cruces", "Montevideo"),
    ("Aguada", "Montevideo"),
]

TYPES = ["apartamento", "casa", "monoambiente", "ph"]
OPERATIONS = ["venta", "alquiler"]

DESCRIPTIONS = [
    "Luminoso, piso alto con vista despejada. Edificio con portería.",
    "Reciclado a nuevo, cocina integrada y excelente distribución.",
    "Ideal inversión o primera vivienda, cerca de servicios y transporte.",
    "Amplio living comedor, dormitorios con placares. Listo para entrar.",
    "Zona residencial tranquila, a pasos de rambla y comercios.",
    "Oportunidad: precio competitivo para la zona. Bajo gastos comunes.",
    "Planta baja con patio. Mascotas bienvenidas según reglamento.",
    "Doble frente, muy silencioso. Apto profesional u hogar.",
]


def _price(operation: str, bedrooms: int, area: float) -> tuple[float, float | None]:
    if operation == "venta":
        base = 85000 + bedrooms * 35000 + area * 420
        base *= random.uniform(0.85, 1.25)
        return round(base, -2), None
    base = 450 + bedrooms * 180 + area * 4.5
    base *= random.uniform(0.9, 1.3)
    expenses = round(random.uniform(80, 350), 0)
    return round(base, 0), expenses


def _bedrooms_for_type(ptype: str) -> int:
    if ptype == "monoambiente":
        return 0
    if ptype == "casa":
        return random.randint(2, 4)
    return random.randint(1, 3)


def build_properties(count: int = 100) -> list[dict]:
    rows = []
    for i in range(1, count + 1):
        code = f"PROP-{i:03d}"
        ptype = random.choice(TYPES)
        operation = random.choice(OPERATIONS)
        neighborhood, city = random.choice(NEIGHBORHOODS)
        bedrooms = _bedrooms_for_type(ptype)
        bathrooms = max(1, bedrooms if bedrooms else 1)
        if ptype == "casa" and random.random() > 0.5:
            bathrooms += 1
        area = round(
            random.uniform(28, 45)
            if ptype == "monoambiente"
            else random.uniform(45, 220),
            0,
        )
        price, expenses = _price(operation, bedrooms, area)
        has_garage = 1 if random.random() > 0.55 or ptype == "casa" else 0
        has_terrace = 1 if random.random() > 0.6 else 0
        pets = 1 if random.random() > 0.45 else 0
        title = (
            f"{ptype.capitalize()} {bedrooms or 1} amb en {neighborhood}"
            if ptype != "monoambiente"
            else f"Monoambiente en {neighborhood}"
        )
        desc = random.choice(DESCRIPTIONS)
        if has_garage:
            desc += " Incluye garaje/cochera."
        if has_terrace:
            desc += " Terraza o balcón."
        rows.append(
            {
                "code": code,
                "title": title,
                "property_type": ptype,
                "operation": operation,
                "neighborhood": neighborhood,
                "city": city,
                "price": price,
                "currency": "USD",
                "expenses": expenses,
                "bedrooms": bedrooms,
                "bathrooms": bathrooms,
                "area_m2": area,
                "has_garage": has_garage,
                "has_terrace": has_terrace,
                "pets_allowed": pets,
                "description": desc,
                "address_hint": f"{neighborhood}, {city}",
            }
        )
    return rows


def seed(tenant_id: str | None = None, count: int = 100) -> int:
    tenant = tenant_id or get_settings().tenant_id
    props = build_properties(count)
    with get_connection() as conn:
        conn.execute("DELETE FROM properties WHERE tenant_id = ?", (tenant,))
        rows = [
            (
                tenant,
                p["code"],
                p["title"],
                p["property_type"],
                p["operation"],
                p["neighborhood"],
                p["city"],
                p["price"],
                p["currency"],
                p["expenses"],
                p["bedrooms"],
                p["bathrooms"],
                p["area_m2"],
                p["has_garage"],
                p["has_terrace"],
                p["pets_allowed"],
                p["description"],
                p["address_hint"],
            )
            for p in props
        ]
        conn.executemany(
            """INSERT INTO properties
               (tenant_id, code, title, property_type, operation, neighborhood, city,
                price, currency, expenses, bedrooms, bathrooms, area_m2,
                has_garage, has_terrace, pets_allowed, status, description, address_hint)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'available', ?, ?)""",
            rows,
        )
    return len(props)


if __name__ == "__main__":
    n = seed()
    print(f"Seed OK: {n} propiedades para tenant '{get_settings().tenant_id}'")
