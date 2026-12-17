def test_registro_y_login(client):
    r = client.post("/auth/register", json={"email": "ana@test.com", "password": "clave-segura-123"})
    assert r.status_code == 201
    assert "password" not in r.json()  # nunca devolvemos la contraseña

    r = client.post("/auth/token", data={"username": "ana@test.com", "password": "clave-segura-123"})
    assert r.status_code == 200
    assert r.json()["token_type"] == "bearer"


def test_email_duplicado(client):
    datos = {"email": "ana@test.com", "password": "clave-segura-123"}
    client.post("/auth/register", json=datos)
    assert client.post("/auth/register", json=datos).status_code == 409


def test_login_con_clave_incorrecta(client):
    client.post("/auth/register", json={"email": "ana@test.com", "password": "clave-segura-123"})
    r = client.post("/auth/token", data={"username": "ana@test.com", "password": "otra-clave-999"})
    assert r.status_code == 401


def test_endpoint_protegido_sin_token(client):
    assert client.get("/auth/me").status_code == 401


def test_token_invalido(client):
    r = client.get("/auth/me", headers={"Authorization": "Bearer token-trucho"})
    assert r.status_code == 401


def test_me_con_token(client, auth_headers):
    r = client.get("/auth/me", headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["email"] == "lucas@test.com"
