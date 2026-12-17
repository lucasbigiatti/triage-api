"""Configuración de la app.

Todos los valores se leen de variables de entorno (o del archivo .env).
Así no hay claves ni contraseñas escritas en el código.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Base de datos: por defecto SQLite (para correr rápido sin instalar nada).
    # En Docker se usa PostgreSQL (ver docker-compose.yml).
    database_url: str = "sqlite:///./triage.db"

    # JWT
    jwt_secret: str = "cambiar-esta-clave-en-produccion"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60

    # IA
    # "anthropic" = llama a la API real de Claude (necesita ANTHROPIC_API_KEY)
    # "fake"      = respuestas simuladas (para tests o para probar sin gastar)
    ai_provider: str = "fake"
    anthropic_api_key: str = ""
    ai_model: str = "claude-haiku-5-5"
    ai_max_tokens: int = 1024

    # Control de costos
    ai_daily_token_limit: int = 50_000  # tokens por usuario por día
    # Precios en USD por millón de tokens. Revisar la página de precios de Anthropic.
    price_input_per_mtok: float = 0.10
    price_output_per_mtok: float = 0.50
    price_cache_write_per_mtok: float = 0.125
    price_cache_read_per_mtok: float = 0.01


settings = Settings()
