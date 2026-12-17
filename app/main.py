"""Punto de entrada de la API.

Correr con:  uvicorn app.main:app --reload
Documentación interactiva (OpenAPI / Swagger):  http://localhost:8000/docs
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import Base, engine
from app.routers import auth, tickets, usage


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Crea las tablas si no existen (en un proyecto más grande usaría Alembic).
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Triage API",
    description="API que clasifica reclamos de clientes con IA (Claude), con JWT y control de costos.",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(auth.router)
app.include_router(tickets.router)
app.include_router(usage.router)


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok"}
