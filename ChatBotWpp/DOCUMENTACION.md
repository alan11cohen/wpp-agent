# ChatBotWpp — Documentación completa

Bot de WhatsApp (Meta Cloud API) con panel web para dueños de negocio. Soporta **restaurantes** (menú PDF + RAG + reservas) e **inmobiliarias** (catálogo + recomendaciones + visitas + Google Calendar).

---

## Índice

1. [Arquitectura y decisiones](#arquitectura-y-decisiones)
2. [Requisitos](#requisitos)
3. [Instalación (primera vez)](#instalación-primera-vez)
4. [Levantar el proyecto (día a día)](#levantar-el-proyecto-día-a-día)
5. [Configurar WhatsApp / Meta (webhook)](#configurar-whatsapp--meta-webhook)
6. [Configurar ngrok](#configurar-ngrok)
7. [Variables de entorno](#variables-de-entorno)
8. [Modo restaurante](#modo-restaurante)
9. [Modo inmobiliaria](#modo-inmobiliaria)
10. [Google Calendar](#google-calendar)
11. [Probar por WhatsApp](#probar-por-whatsapp)
12. [Panel web (frontend)](#panel-web-frontend)
13. [Vender el producto (resumen)](#vender-el-producto-resumen)
14. [Problemas frecuentes](#problemas-frecuentes)
15. [Estructura del código](#estructura-del-código)

---

## Arquitectura y decisiones

### Qué hace el sistema

```
Cliente escribe por WhatsApp
    → Meta envía POST a tu /webhook
    → Backend procesa (reserva, búsqueda, RAG)
    → Respuesta por Graph API
    → Dueño ve datos en panel React
```

### Decisiones técnicas importantes (research)

| Tema | Decisión | Por qué |
|------|----------|---------|
| **Vector store** | SQLite + embeddings (no Chroma) | Chroma crasheaba en Windows + Python 3.14; SQLite es estable |
| **LlamaIndex** | No obligatorio | Mismo RAG se logra con OpenAI + SQLite; menos dependencias |
| **Escalabilidad RAG** | BD propia + cola + pgvector después | La escala viene de arquitectura multi-tenant, no del framework |
| **Reservas / visitas** | SQLite como fuente de verdad | Control de cupos, estados, multi-tenant |
| **Google Calendar** | Espejo opcional (sync al confirmar) | El dueño ve citas en su agenda; la lógica de negocio queda en tu BD |
| **Calendly** | No como motor del chat | Sirve como link; no reemplaza flujo conversacional |
| **Inmobiliaria 100 props** | SQL + filtros + LLM para criterios | No alcanza solo RAG; precios/zona deben ser datos estructurados |
| **Verticales** | `BUSINESS_VERTICAL` en `.env` | Un código, packs distintos (restaurant / real_estate) |

### Modelo multi-tenant (futuro vendible)

- Hoy: un negocio por `TENANT_ID` + un `.env`.
- Para vender: cada cliente = `tenant_id`, su WABA, su catálogo/menú, su Calendar, login en panel.

---

## Requisitos

- Python 3.11+ (3.14 funciona con SQLite; evitar Chroma)
- Node.js 18+ (frontend)
- Cuenta [Meta for Developers](https://developers.facebook.com/)
- Cuenta OpenAI (recomendado)
- ngrok con cuenta verificada (desarrollo local)
- Google Cloud (opcional, para Calendar)

---

## Instalación (primera vez)

### Backend

**PowerShell:**

```powershell
cd "c:\Users\Rcohe\OneDrive\Escritorio\ChatBotWpp"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Editá `.env` (ver sección [Variables de entorno](#variables-de-entorno)).

### Inmobiliaria: cargar 100 propiedades de demo

**PowerShell:**

```powershell
.\.venv\Scripts\python.exe scripts\seed_properties.py
```

**Git Bash:**

```bash
cd ~/OneDrive/Escritorio/ChatBotWpp
.venv/Scripts/python.exe scripts/seed_properties.py
```

Salida esperada: `Seed OK: 100 propiedades`.

### Frontend

```powershell
cd frontend
npm install
```

---

## Levantar el proyecto (día a día)

Necesitás **hasta 3 terminales**:

### Terminal 1 — API

```powershell
cd "c:\Users\Rcohe\OneDrive\Escritorio\ChatBotWpp"
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Comprobar: http://localhost:8000/health → `{"status":"ok"}`

### Terminal 2 — Panel React

```powershell
cd "c:\Users\Rcohe\OneDrive\Escritorio\ChatBotWpp\frontend"
npm run dev
```

Abrir: http://localhost:5173

### Terminal 3 — ngrok (solo para WhatsApp en local)

```powershell
ngrok http 8000
```

Copiá la URL HTTPS que muestra ngrok (ej. `https://abc123.ngrok-free.app`).

---

## Configurar WhatsApp / Meta (webhook)

### Dónde pegar la URL del webhook

1. Entrá a **[Meta for Developers](https://developers.facebook.com/)**
2. **Mis aplicaciones** → elegí tu app
3. En el menú izquierdo: **WhatsApp** → **Configuración**  
   (en inglés: **WhatsApp** → **Configuration**)  
   - A veces aparece como **API Setup** en el onboarding; el webhook está en **Configuration**.
4. Sección **Webhook** → botón **Editar** / **Configurar**
5. Completá:

| Campo | Valor |
|-------|--------|
| **URL de devolución de llamada** (Callback URL) | `https://TU-SUBDOMINIO.ngrok-free.app/webhook` |
| **Token de verificación** (Verify token) | El mismo que `WHATSAPP_VERIFY_TOKEN` en tu `.env` |

**Importante:** la URL debe terminar en `/webhook`, no solo el dominio de ngrok.

6. Guardá. Meta hará un GET de verificación; en la terminal de uvicorn deberías ver `GET /webhook` → **200 OK**.
7. En la misma pantalla, en **Campos del webhook** (Webhook fields), suscribí **`messages`** (activar toggle).

### Enlaces directos útiles

- Consola de apps: https://developers.facebook.com/apps/
- Documentación webhook WhatsApp: https://developers.facebook.com/docs/whatsapp/cloud-api/guides/set-up-webhooks

### Número de prueba

En **WhatsApp** → **API Setup** (o **Empezar a usar la API**):

- Anotá el **número de prueba** de WhatsApp Business.
- Agregá tu celular en **To** / **Números de prueba** y verificá el código por WhatsApp.

---

## Configurar ngrok

1. Cuenta gratis: https://dashboard.ngrok.com/signup
2. Authtoken: https://dashboard.ngrok.com/get-started/your-authtoken
3. Una sola vez:

```powershell
ngrok config add-authtoken TU_TOKEN
```

4. Cada sesión de desarrollo:

```powershell
ngrok http 8000
```

Si reiniciás ngrok, la URL cambia → **actualizá la Callback URL en Meta**.

---

## Variables de entorno

Archivo: `.env` en la raíz del proyecto.

### Obligatorias (WhatsApp)

```env
WHATSAPP_ACCESS_TOKEN=...
WHATSAPP_PHONE_NUMBER_ID=...
WHATSAPP_VERIFY_TOKEN=un_texto_que_vos_definis
```

El token de Meta **vence** (~24 h si es temporal). Si el bot deja de enviar: generá uno nuevo en Meta y reiniciá uvicorn.

### Negocio / vertical

```env
BUSINESS_VERTICAL=real_estate
# o: restaurant

BUSINESS_NAME=Nombre del negocio
TENANT_ID=default
```

### OpenAI (recomendado)

```env
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini
```

### Panel y CORS

```env
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
ADMIN_API_KEY=opcional_clave_para_subir_pdfs
```

### Google Calendar (opcional)

```env
GOOGLE_CLIENT_ID=....apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=...
GOOGLE_REDIRECT_URI=http://localhost:8000/api/oauth/google/callback
FRONTEND_URL=http://localhost:5173
```

Plantilla completa: `.env.example`

---

## Modo restaurante

```env
BUSINESS_VERTICAL=restaurant
BUSINESS_NAME=Mi Restaurante
```

1. Panel → subir **menú PDF** (o `samples/menu_restaurante_prueba.pdf`)
2. WhatsApp: preguntas sobre carta, precios, horarios
3. WhatsApp: `reservar` → día → hora → personas → nombre → `sí`
4. Panel → **Reservas**

Generar PDF de prueba:

```powershell
.\.venv\Scripts\python.exe scripts\generate_sample_menu.py
```

---

## Modo inmobiliaria

```env
BUSINESS_VERTICAL=real_estate
BUSINESS_NAME=Inmobiliaria Demo Montevideo
```

1. Seeder: `scripts/seed_properties.py` (100 propiedades Montevideo)
2. Panel → **Catálogo** + **Google Calendar** + **Visitas agendadas**
3. WhatsApp:

| Mensaje | Acción |
|---------|--------|
| `Busco 2 dorm en Pocitos hasta 200000` | Recomendaciones |
| `info PROP-042` | Ficha |
| `visitar PROP-042` | Agenda visita |

---

## Google Calendar

### Google Cloud (resumen)

1. Proyecto en https://console.cloud.google.com/
2. Habilitar **Google Calendar API**
3. **Pantalla de consentimiento OAuth** → datos básicos + tu email
4. **Permisos:** scope `https://www.googleapis.com/auth/calendar.events`
5. **Usuarios de prueba:** agregar tu Gmail (ej. en https://console.cloud.google.com/auth/audience)
6. **Credenciales** → OAuth **Aplicación web**:
   - Redirect: `http://localhost:8000/api/oauth/google/callback`
   - Orígenes JS (opcional): `http://localhost:5173`, `http://localhost:8000`
7. Copiar Client ID y Secret al `.env`
8. Reiniciar uvicorn
9. Panel → **Conectar Google Calendar**

### Errores OAuth frecuentes

| Error | Solución |
|-------|----------|
| `access_denied` / app en prueba | Agregar tu Gmail en **Usuarios de prueba** |
| `Missing code verifier` | Clic de nuevo en Conectar (no reutilizar URL vieja del callback) |
| Calendar conectado pero sin evento | Revisar logs uvicorn al confirmar visita con `sí` |

---

## Probar por WhatsApp

1. uvicorn + ngrok activos
2. Webhook en Meta con `/webhook` y campo `messages`
3. Tu celular como número de prueba en Meta
4. Escribir al **número de prueba** de Meta (no al revés)

Logs útiles en terminal uvicorn:

```
Mensaje de 598... : ...
Respuesta enviada a 598...
```

---

## Panel web (frontend)

| URL | Uso |
|-----|-----|
| http://localhost:5173 | Panel dueños |
| http://localhost:8000/docs | API interactiva |

**Restaurante:** PDF + conocimiento + reservas.  
**Inmobiliaria:** catálogo + Calendar + visitas.

Si el panel queda en "Cargando…": el backend no responde en 8000.

---

## Vender el producto (resumen)

### Qué vendés

Asistente WhatsApp que **responde con la info del negocio** y **agenda** (mesas o visitas), con panel para el dueño.

### Verticales naturales

- Restaurantes (menú + reserva)
- Inmobiliarias (catálogo + visita + Calendar)
- Clínicas, gimnasios, talleres (mismo motor de turnos + FAQ)

### Modelo comercial sugerido

- **Piloto:** setup inicial + mensual
- Luego **SaaS multi-tenant** (cada negocio = tenant)
- No prometer "cualquier BD del cliente" en v1; RAG PDF + catálogo SQL alcanza

### Mensaje corto para redes (DM a negocio)

```
Hola [nombre], ¿cómo va?

Ayudo a negocios a atender consultas y reservas/visitas por WhatsApp con un asistente automático (responde con la info del negocio y agenda citas).

¿Te interesaría ver una demo de 10 min? Sin compromiso.
```

---

## Problemas frecuentes

| Síntoma | Causa | Solución |
|---------|-------|----------|
| Meta no valida webhook | Falta `/webhook` en la URL | Usar `https://xxx.ngrok-free.app/webhook` |
| `404` en GET `/` | URL sin `/webhook` | Igual que arriba |
| ngrok `ERR_NGROK_4018` | Sin authtoken | `ngrok config add-authtoken` |
| `401` al enviar mensaje | Token Meta vencido | Nuevo token en `.env`, reiniciar uvicorn |
| Panel sin inmobiliaria | Falta `BUSINESS_VERTICAL=real_estate` | Editar `.env`, reiniciar uvicorn |
| 0 propiedades | Sin seeder | `python scripts/seed_properties.py` |
| Reserva en WA pero no en panel | Filtro por fecha del turno | Panel → "Ver próximas" o elegir fecha del turno |
| Git Bash no activa venv | Sintaxis distinta | `.venv/Scripts/python.exe` en lugar de `Activate.ps1` |
| Rutas con `\` en Bash | Backslash escapa caracteres | Usar `scripts/seed_properties.py` con `/` |

---

## Estructura del código

```
ChatBotWpp/
├── app/
│   ├── main.py              # FastAPI
│   ├── whatsapp.py          # Webhook Meta
│   ├── agent.py             # Agente restaurante (RAG)
│   ├── documents.py         # Upload PDF + /info
│   ├── google_oauth.py      # OAuth Calendar
│   ├── realestate_api.py    # API propiedades
│   ├── reservations_api.py  # API reservas/visitas
│   ├── booking/             # Flujo reserva restaurante
│   ├── realestate/          # Búsqueda, visitas, agente
│   ├── rag/                 # PDF → SQLite embeddings
│   └── integrations/        # Google Calendar
├── frontend/                # Panel React (Vite)
├── scripts/
│   ├── seed_properties.py   # 100 propiedades demo
│   └── generate_sample_menu.py
├── samples/                 # PDF menú prueba
├── data/                    # rag.db (SQLite, gitignored)
├── .env
└── DOCUMENTACION.md         # Este archivo
```

---

## Checklist rápido

```
□ pip install -r requirements.txt
□ .env configurado
□ seed_properties.py (si inmobiliaria)
□ uvicorn :8000
□ npm run dev → :5173
□ ngrok http 8000
□ Meta → WhatsApp → Configuration → Webhook → URL + token + messages
□ Celular en números de prueba Meta
□ (Opcional) Google Calendar conectado en panel
```

---

*Última actualización: junio 2026 — proyecto ChatBotWpp (restaurant + real_estate).*
