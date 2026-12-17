from app.config import settings


def test_crear_ticket_clasifica_con_ia(client, auth_headers):
    r = client.post(
        "/tickets",
        json={"texto": "Recibí un mail de phishing y creo que me hackearon la cuenta"},
        headers=auth_headers,
    )
    assert r.status_code == 201
    data = r.json()
    assert data["categoria"] == "seguridad"
    assert data["prioridad"] == "critica"


def test_listar_solo_mis_tickets(client, auth_headers):
    client.post("/tickets", json={"texto": "El sistema está muy lento hoy"}, headers=auth_headers)

    # Otro usuario no ve los tickets de Lucas
    client.post("/auth/register", json={"email": "otro@test.com", "password": "clave-segura-123"})
    tok = client.post("/auth/token", data={"username": "otro@test.com", "password": "clave-segura-123"})
    otro = {"Authorization": f"Bearer {tok.json()['access_token']}"}

    assert len(client.get("/tickets", headers=auth_headers).json()) == 1
    assert client.get("/tickets", headers=otro).json() == []
    assert client.get("/tickets/1", headers=otro).status_code == 404


def test_registra_uso_y_costo(client, auth_headers):
    client.post("/tickets", json={"texto": "No puedo entrar con mi contraseña"}, headers=auth_headers)
    uso = client.get("/usage", headers=auth_headers).json()
    assert uso["llamadas"] == 1
    assert uso["errores"] == 0
    # El cliente falso hace 2 pasos de 300 + 80 tokens cada uno
    assert uso["tokens_usados_hoy"] == 760
    assert uso["costo_usd_hoy"] > 0


def test_limite_diario(client, auth_headers, monkeypatch):
    monkeypatch.setattr(settings, "ai_daily_token_limit", 500)
    texto = {"texto": "El sistema está muy lento hoy"}
    assert client.post("/tickets", json=texto, headers=auth_headers).status_code == 201
    # Ya gastó 760 tokens > 500: la siguiente llamada se bloquea
    assert client.post("/tickets", json=texto, headers=auth_headers).status_code == 429


def test_salida_invalida_de_la_ia(client, auth_headers, monkeypatch):
    """Si la IA devuelve una categoría que no existe, la API responde 502 y lo registra."""
    from types import SimpleNamespace
    from app.ai import service

    class ClienteRoto:
        class messages:
            @staticmethod
            def create(**kwargs):
                bloque = SimpleNamespace(
                    type="tool_use", id="x", name="registrar_analisis",
                    input={"categoria": "inventada", "prioridad": "alta", "resumen": "r", "accion_sugerida": "a"},
                )
                uso = SimpleNamespace(input_tokens=10, output_tokens=5)
                return SimpleNamespace(content=[bloque], stop_reason="tool_use", usage=uso)

    monkeypatch.setattr(service, "get_ai_client", lambda: ClienteRoto())
    r = client.post("/tickets", json={"texto": "Texto de prueba largo"}, headers=auth_headers)
    assert r.status_code == 502
    assert client.get("/usage", headers=auth_headers).json()["errores"] == 1
