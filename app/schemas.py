"""Esquemas Pydantic: validan lo que entra y lo que sale de la API.

FastAPI los usa también para generar la documentación OpenAPI (/docs).
"""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---------- Usuarios / Auth ----------
class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ---------- Tickets ----------
class TicketCreate(BaseModel):
    texto: str = Field(min_length=10, max_length=5000)


class AnalisisIA(BaseModel):
    """Salida estructurada que le pedimos a la IA.

    Si el modelo devuelve algo que no cumple este esquema, Pydantic lo rechaza.
    """
    categoria: Literal["seguridad", "acceso", "rendimiento", "facturacion", "red", "otro"] = Field(
        description=(
            "seguridad: ataques, phishing, malware, cuentas hackeadas o accesos sospechosos. "
            "acceso: problemas de usuario, contraseña, permisos o cuentas bloqueadas. "
            "rendimiento: el sistema anda lento, se cuelga o está caído. "
            "facturacion: cobros, facturas, pagos o reintegros. "
            "red: problemas de conexión a internet, VPN, wifi o red interna. "
            "otro: cualquier caso que no encaje en las anteriores."
        )
    )
    prioridad: Literal["baja", "media", "alta", "critica"]
    resumen: str = Field(max_length=300)
    accion_sugerida: str = Field(max_length=500)


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    texto: str
    categoria: str | None
    prioridad: str | None
    resumen: str | None
    accion_sugerida: str | None
    created_at: datetime


# ---------- Uso de IA ----------
class UsageSummary(BaseModel):
    fecha: str
    llamadas: int
    errores: int
    tokens_usados_hoy: int
    limite_diario_tokens: int
    costo_usd_hoy: float
    latencia_promedio_ms: float
