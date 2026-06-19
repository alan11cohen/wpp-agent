# ChatBot WhatsApp

Bot de WhatsApp (Meta Cloud API) con panel para dueños. Verticales: **restaurantes** (menú PDF + RAG + reservas) e **inmobiliarias** (catálogo + recomendaciones + visitas + Google Calendar).

📄 **Documentación completa, research y guía de Meta webhook:** [DOCUMENTACION.md](./DOCUMENTACION.md)

## Flujo

1. Subís el **menú en PDF** → se indexa en SQLite (embeddings OpenAI).
2. Un comensal escribe por WhatsApp → webhook → búsqueda en el menú → respuesta breve en español.

## Instalación

```powershell
cd ChatBotWpp
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Completá `.env` (Meta, OpenAI, `RESTAURANT_NAME`, opcional `ADMIN_API_KEY`).

## Arrancar

**Terminal 1 — API:**
```powershell
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Terminal 2 — Panel para dueños (React):**
```powershell
cd frontend
npm install
npm run dev
```

Abrí http://localhost:5173 — login con la misma clave que `ADMIN_API_KEY` en `.env`.

**Terminal 3 — WhatsApp (desarrollo):**
```powershell
ngrok http 8000
```

Webhook en Meta: `https://TU-URL.ngrok-free.app/webhook`

En `.env` del backend agregá:
```env
ADMIN_API_KEY=tu-clave-secreta
RESTAURANT_NAME=Nombre del Local
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

## Subir menú

Desde el **panel React** (arrastrar PDF) o desde http://localhost:8000/docs.

## Probar por WhatsApp

Escribí al número de prueba de Meta, por ejemplo:

- "¿Tienen opciones vegetarianas?"
- "¿Cuál es el horario?"
- "¿Cuánto sale la milanesa?"

Si la info está en el PDF, responde con eso; si no, dice que no tiene el dato (sin inventar).

## Reservas por WhatsApp

El cliente escribe **reservar** (o mesa, turno, disponibilidad) y el bot guía:

1. Día → 2. Hora → 3. Personas → 4. Nombre → 5. Confirmar con **sí**

Las reservas se guardan en SQLite. En el panel React ves **Reservas del día** y podés cancelar.

Config en `.env`: `BOOKING_MAX_COVERS_PER_SLOT`, horarios almuerzo/cena, `BOOKING_CLOSED_WEEKDAYS=6` (domingo).

## Estructura

```
app/
  main.py
  whatsapp.py      # webhook Meta
  agent.py         # orquesta RAG o fallback
  documents.py     # upload PDF
  rag/
    ingest.py      # PDF → chunks → embeddings
    query.py       # pregunta → contexto → GPT
    store.py       # SQLite + búsqueda vectorial
    prompts.py     # prompts restaurante
```

## Variables nuevas

| Variable | Uso |
|----------|-----|
| `RESTAURANT_NAME` | Nombre en las respuestas |
| `TENANT_ID` | ID del negocio (multi-cliente después) |
| `ADMIN_API_KEY` | Protege subida de PDFs |
| `RAG_DB_PATH` | Base vectorial SQLite (`./data/rag.db`) |

## Próximos pasos (producto)

- Front para el dueño (subir PDF sin Postman)
- Un `tenant_id` por restaurante + `phone_number_id` en DB
- Excel de platos → tablas + SQL para precios exactos
- Deploy sin ngrok
