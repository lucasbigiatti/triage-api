"""Configuración de los tests: base de datos SQLite en memoria y cliente de IA falso."""
import os

os.environ["AI_PROVIDER"] = "fake"  # nunca llamar a la API real en los tests

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app

engine = create_engine(
    "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
)
TestingSession = sessionmaker(bind=engine, autoflush=False)


def override_get_db():
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def base_limpia():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def auth_headers(client):
    client.post("/auth/register", json={"email": "lucas@test.com", "password": "clave-segura-123"})
    r = client.post("/auth/token", data={"username": "lucas@test.com", "password": "clave-segura-123"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
