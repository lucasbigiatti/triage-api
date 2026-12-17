"""Cálculo del costo de una llamada a la IA a partir de los tokens usados."""
from app.config import settings


def calcular_costo_usd(
    input_tokens: int,
    output_tokens: int,
    cache_write_tokens: int = 0,
    cache_read_tokens: int = 0,
) -> float:
    por_millon = 1_000_000
    costo = (
        input_tokens * settings.price_input_per_mtok
        + output_tokens * settings.price_output_per_mtok
        + cache_write_tokens * settings.price_cache_write_per_mtok
        + cache_read_tokens * settings.price_cache_read_per_mtok
    ) / por_millon
    return round(costo, 6)
