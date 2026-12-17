"""Lógica principal de IA: analizar un ticket.

Acá se ven los conceptos que pide la búsqueda:
1. Tool use / function calling: el modelo puede pedir que ejecutemos
   la función "buscar_tickets_previos" para tener contexto.
2. Salida estructurada: el modelo termina llamando a "registrar_analisis",
   cuyo esquema sale del modelo Pydantic AnalisisIA. Después validamos con Pydantic.
3. Prompt caching: el prompt de sistema se marca con cache_control.
4. Límite de consumo y costos: antes de llamar revisamos el límite diario,
   y después guardamos tokens, costo, latencia y errores en la tabla ai_usage.
"""
import time
from datetime import datetime, timezone

from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.client import get_ai_client
from app.ai.pricing import calcular_costo_usd
from app.config import settings
from app.models import AIUsage, Ticket
from app.schemas import AnalisisIA

MAX_PASOS = 3  # máximo de idas y vueltas con el modelo (evita loops infinitos y gasto)

SYSTEM_PROMPT = (
    "Sos un analista de soporte de una empresa de seguridad informática. "
    "Recibís reclamos de clientes y los clasificás. "
    "Si te sirve, usá la herramienta buscar_tickets_previos para ver el historial del usuario. "
    "Siempre terminá llamando a la herramienta registrar_analisis con tu clasificación. "
    "Considerá 'critica' cualquier posible incidente de seguridad activo."
)

TOOLS = [
    {
        "name": "buscar_tickets_previos",
        "description": "Devuelve los últimos tickets del mismo usuario con su categoría y prioridad.",
        "input_schema": {
            "type": "object",
            "properties": {"limite": {"type": "integer", "minimum": 1, "maximum": 10}},
            "required": ["limite"],
        },
    },
    {
        "name": "registrar_analisis",
        "description": "Registra la clasificación final del ticket.",
        # El esquema JSON sale directamente del modelo Pydantic.
        "input_schema": AnalisisIA.model_json_schema(),
    },
]


def tokens_usados_hoy(db: Session, user_id: int) -> int:
    inicio_dia = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    total = db.scalar(
        select(
            func.coalesce(
                func.sum(
                    AIUsage.input_tokens
                    + AIUsage.output_tokens
                    + AIUsage.cache_write_tokens
                    + AIUsage.cache_read_tokens
                ),
                0,
            )
        ).where(AIUsage.user_id == user_id, AIUsage.created_at >= inicio_dia)
    )
    return int(total)


def _buscar_tickets_previos(db: Session, user_id: int, limite: int) -> str:
    """Función real que se ejecuta cuando el modelo la pide."""
    tickets = db.scalars(
        select(Ticket)
        .where(Ticket.user_id == user_id, Ticket.categoria.is_not(None))
        .order_by(Ticket.id.desc())
        .limit(min(limite, 10))
    ).all()
    if not tickets:
        return "El usuario no tiene tickets previos."
    return "\n".join(f"- #{t.id} [{t.categoria}/{t.prioridad}] {t.resumen}" for t in tickets)


def analizar_ticket(db: Session, user_id: int, texto: str) -> AnalisisIA:
    # 1) Control de consumo ANTES de gastar.
    if tokens_usados_hoy(db, user_id) >= settings.ai_daily_token_limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Superaste el límite diario de uso de IA. Probá mañana.",
        )

    client = get_ai_client()
    mensajes = [{"role": "user", "content": texto}]
    totales = {"input": 0, "output": 0, "cache_write": 0, "cache_read": 0}
    inicio = time.perf_counter()

    try:
        for paso in range(MAX_PASOS):
            # En el último paso obligamos al modelo a dar la respuesta final.
            ultimo_paso = paso == MAX_PASOS - 1
            tool_choice = (
                {"type": "tool", "name": "registrar_analisis"} if ultimo_paso else {"type": "auto"}
            )

            respuesta = client.messages.create(
                model=settings.ai_model,
                max_tokens=settings.ai_max_tokens,
                # 2) Prompt caching: el prompt de sistema se reutiliza entre llamadas.
                system=[{"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
                tools=TOOLS,
                tool_choice=tool_choice,
                messages=mensajes,
            )
            _sumar_uso(totales, respuesta.usage)

            bloques_tool = [b for b in respuesta.content if b.type == "tool_use"]

            # 3) Salida estructurada: si llamó a registrar_analisis, validamos y terminamos.
            final = next((b for b in bloques_tool if b.name == "registrar_analisis"), None)
            if final:
                analisis = AnalisisIA.model_validate(final.input)
                _registrar_uso(db, user_id, totales, inicio, "ok", None)
                return analisis

            if not bloques_tool:
                # El modelo respondió texto suelto: le recordamos que use la herramienta.
                mensajes.append({"role": "assistant", "content": _a_dict(respuesta.content)})
                mensajes.append({"role": "user", "content": "Usá registrar_analisis para responder."})
                continue

            # 4) Tool use: ejecutamos las funciones que pidió y le devolvemos el resultado.
            mensajes.append({"role": "assistant", "content": _a_dict(respuesta.content)})
            resultados = []
            for bloque in bloques_tool:
                if bloque.name == "buscar_tickets_previos":
                    salida = _buscar_tickets_previos(db, user_id, int(bloque.input.get("limite", 3)))
                else:
                    salida = f"Herramienta desconocida: {bloque.name}"
                resultados.append({"type": "tool_result", "tool_use_id": bloque.id, "content": salida})
            mensajes.append({"role": "user", "content": resultados})

        raise RuntimeError("El modelo no devolvió un análisis")

    except ValidationError as e:
        _registrar_uso(db, user_id, totales, inicio, "error", f"Salida inválida: {e}")
        raise HTTPException(status_code=502, detail="La IA devolvió una respuesta con formato inválido")
    except HTTPException:
        raise
    except Exception as e:  # errores de red, de la API, etc.
        _registrar_uso(db, user_id, totales, inicio, "error", str(e)[:500])
        raise HTTPException(status_code=502, detail="Error al consultar el servicio de IA")


# ---------------- helpers ----------------
def _sumar_uso(totales: dict, usage) -> None:
    totales["input"] += usage.input_tokens or 0
    totales["output"] += usage.output_tokens or 0
    totales["cache_write"] += getattr(usage, "cache_creation_input_tokens", 0) or 0
    totales["cache_read"] += getattr(usage, "cache_read_input_tokens", 0) or 0


def _registrar_uso(db: Session, user_id: int, totales: dict, inicio: float, estado: str, error: str | None):
    db.add(
        AIUsage(
            user_id=user_id,
            model=settings.ai_model,
            input_tokens=totales["input"],
            output_tokens=totales["output"],
            cache_write_tokens=totales["cache_write"],
            cache_read_tokens=totales["cache_read"],
            cost_usd=calcular_costo_usd(
                totales["input"], totales["output"], totales["cache_write"], totales["cache_read"]
            ),
            latency_ms=int((time.perf_counter() - inicio) * 1000),
            status=estado,
            error=error,
        )
    )
    db.commit()


def _a_dict(bloques) -> list[dict]:
    """Convierte los bloques de respuesta del SDK a dicts para reenviarlos al modelo."""
    salida = []
    for b in bloques:
        if b.type == "text":
            salida.append({"type": "text", "text": b.text})
        elif b.type == "tool_use":
            salida.append({"type": "tool_use", "id": b.id, "name": b.name, "input": b.input})
    return salida
