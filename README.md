# Triage API

API REST en **FastAPI** que recibe reclamos de clientes y los clasifica con **IA (Claude)**: categoría, prioridad, resumen y acción sugerida.

## Qué incluye

- **Autenticación OAuth2 + JWT**: registro, login (`/auth/token`) y endpoints protegidos.
- **Integración con la API de Claude**:
  - **Tool use / function calling**: el modelo puede pedir el historial de tickets del usuario.
  - **Salida estructurada**: la respuesta se valida con un modelo Pydantic.
  - **Prompt caching** del prompt de sistema.
- **Control de consumo y costos**: límite diario de tokens por usuario (devuelve 429), registro de tokens, costo, latencia y errores de cada llamada, y endpoint `/usage` para monitorear.
- **OpenAPI**: documentación automática en `/docs`.
- **PostgreSQL + SQLAlchemy**, **Docker Compose** y **tests con pytest**.

## Cómo correrlo

### Opción 1: local (Windows, con SQLite)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload
```

Abrí http://localhost:8000/docs

### Opción 2: Docker (con PostgreSQL)

```powershell
copy .env.example .env
docker compose up --build
```

### Tests

```powershell
pytest -v
```

Los tests usan un cliente de IA simulado, así que no gastan tokens.

## Usar Claude de verdad

En el `.env`:

```
AI_PROVIDER=anthropic
ANTHROPIC_API_KEY=tu-clave
```

## Endpoints

| Método | Ruta | Descripción |
|---|---|---|
| POST | `/auth/register` | Crear usuario |
| POST | `/auth/token` | Login OAuth2, devuelve un JWT |
| GET | `/auth/me` | Usuario actual |
| POST | `/tickets` | Crear ticket y clasificarlo con IA |
| GET | `/tickets` | Listar mis tickets |
| GET | `/tickets/{id}` | Ver un ticket |
| GET | `/usage` | Consumo de IA del día (tokens, costo, errores, latencia) |

## Estructura

```
app/
  main.py          # crea la app y registra las rutas
  config.py        # configuración desde variables de entorno
  database.py      # conexión SQLAlchemy
  models.py        # tablas: users, tickets, ai_usage
  schemas.py       # validación con Pydantic
  security.py      # bcrypt, JWT, usuario actual
  routers/         # endpoints: auth, tickets, usage
  ai/
    client.py      # cliente de Claude (real o simulado)
    service.py     # tool use, salida estructurada, límites y costos
    pricing.py     # cálculo del costo por tokens
tests/
```
