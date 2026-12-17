"""Cliente de IA.

- AnthropicClient real: usa el SDK oficial de Anthropic (Claude).
- FakeClient: imita las respuestas del SDK sin llamar a internet.
  Sirve para los tests y para probar la API sin gastar dinero.
"""
from types import SimpleNamespace

from app.config import settings


def get_ai_client():
    if settings.ai_provider == "anthropic":
        import anthropic

        if not settings.anthropic_api_key:
            raise RuntimeError("Falta ANTHROPIC_API_KEY en el .env")
        # max_retries: el SDK reintenta solo ante errores temporales (429, 5xx).
        return anthropic.Anthropic(
            api_key=settings.anthropic_api_key, max_retries=2, timeout=30.0
        )
    return FakeClient()


# ---------------------------------------------------------------------------
# Cliente falso
# ---------------------------------------------------------------------------
class _FakeMessages:
    def create(self, **kwargs):
        mensajes = kwargs["messages"]
        ultimo = mensajes[-1]
        ya_uso_herramienta = isinstance(ultimo["content"], list) and any(
            bloque.get("type") == "tool_result" for bloque in ultimo["content"]
        )
        uso = SimpleNamespace(
            input_tokens=300,
            output_tokens=80,
            cache_creation_input_tokens=0,
            cache_read_input_tokens=0,
        )

        if not ya_uso_herramienta:
            # 1º paso: el "modelo" pide buscar tickets previos (tool use).
            bloque = SimpleNamespace(
                type="tool_use", id="toolu_fake_1", name="buscar_tickets_previos", input={"limite": 3}
            )
            return SimpleNamespace(content=[bloque], stop_reason="tool_use", usage=uso)

        # 2º paso: devuelve el análisis final (salida estructurada).
        texto = mensajes[0]["content"].lower()
        if any(p in texto for p in ("hack", "phishing", "malware", "virus", "contraseña filtrada")):
            categoria, prioridad = "seguridad", "critica"
        elif any(p in texto for p in ("login", "acceso", "contraseña", "no puedo entrar")):
            categoria, prioridad = "acceso", "alta"
        elif any(p in texto for p in ("lento", "tarda", "caído", "caido")):
            categoria, prioridad = "rendimiento", "media"
        elif any(p in texto for p in ("factura", "cobro", "pago")):
            categoria, prioridad = "facturacion", "media"
        else:
            categoria, prioridad = "otro", "baja"

        bloque = SimpleNamespace(
            type="tool_use",
            id="toolu_fake_2",
            name="registrar_analisis",
            input={
                "categoria": categoria,
                "prioridad": prioridad,
                "resumen": "Resumen generado por el cliente de prueba.",
                "accion_sugerida": "Revisar el caso y contactar al usuario.",
            },
        )
        return SimpleNamespace(content=[bloque], stop_reason="tool_use", usage=uso)


class FakeClient:
    def __init__(self):
        self.messages = _FakeMessages()
