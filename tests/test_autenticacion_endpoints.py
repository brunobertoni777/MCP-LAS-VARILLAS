"""
tests/test_autenticacion_endpoints.py
─────────────────────────────────────
T9 (Parte 03) - Matriz de autenticación (C11).

Matriz parametrizada de TODAS las rutas administrativas: sin header
`X-Admin-Key` → `401`; header inválido → `401`; `401` antes de lógica de
negocio. Las rutas públicas (`GET /api/libros`, `GET /api/libros/{slug}`)
no exigen clave ni responden `401`. La clave no aparece en respuestas ni logs.

App FastAPI mínima con `admin_router` / `publico_router` y
`FakeBookRepository`; sin red ni MongoDB real. Bodies válidos para no
confundir `401` con `422` por orden de dependencias.
"""
import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from config import settings
from repositories.fake import FakeBookRepository
from routers.admin import router as admin_router
from routers.deps import get_repo
from routers.publico import router as publico_router


CLAVE_INVALIDA = "clave-secreta-invalida-no-es-la-real"
AUTH_VALIDA = {"X-Admin-Key": settings.ADMIN_KEY.get_secret_value()}


# Matriz: (método, ruta, body válido o None). Una entrada por ruta admin.
RUTAS_ADMIN = [
    (
        "POST",
        "/api/admin/libros",
        {"titulo": "Libro", "autor": "Autor", "anio": 2024, "fuente_tipo": "primaria"},
    ),
    ("PUT", "/api/admin/cargas/carga-1/partes/1", {"texto": "contenido", "total": 1}),
    ("GET", "/api/admin/cargas/carga-1", None),
    ("POST", "/api/admin/cargas/carga-1/finalizar", {"hash_sha256": "a" * 64}),
    ("GET", "/api/admin/libros", None),
    ("GET", "/api/admin/libros/libro-x", None),
    ("PATCH", "/api/admin/fragmentos/libro-x_01", {"contenido": "nuevo"}),
    ("POST", "/api/admin/libros/libro-x/publicar", None),
    ("POST", "/api/admin/libros/libro-x/despublicar", None),
    ("DELETE", "/api/admin/libros/libro-x", None),
]


@pytest.fixture
def cliente_admin():
    """App mínima con el router admin y un repositorio en memoria."""
    app = FastAPI()
    app.include_router(admin_router)
    app.dependency_overrides[get_repo] = lambda: FakeBookRepository()
    with TestClient(app) as cliente:
        yield cliente
    app.dependency_overrides.clear()


@pytest.fixture
def cliente_publico():
    """App mínima con el router público y un repositorio en memoria."""
    app = FastAPI()
    app.include_router(publico_router)
    app.dependency_overrides[get_repo] = lambda: FakeBookRepository()
    with TestClient(app) as cliente:
        yield cliente
    app.dependency_overrides.clear()


def _invocar(cliente: TestClient, metodo: str, ruta: str, body, headers: dict):
    """Ejecuta una petición con el método, ruta, body y headers dados."""
    if body is None:
        return cliente.request(metodo, ruta, headers=headers)
    return cliente.request(metodo, ruta, json=body, headers=headers)


# ── Rutas admin: 401 sin clave / con clave inválida ──────────────────────────

@pytest.mark.parametrize("metodo,ruta,body", RUTAS_ADMIN, ids=[f"{m} {r}" for m, r, _ in RUTAS_ADMIN])
def test_admin_sin_clave_responde_401(cliente_admin, metodo, ruta, body):
    """Sin header `X-Admin-Key`, toda ruta admin responde 401."""
    resp = _invocar(cliente_admin, metodo, ruta, body, headers={})
    assert resp.status_code == 401


@pytest.mark.parametrize("metodo,ruta,body", RUTAS_ADMIN, ids=[f"{m} {r}" for m, r, _ in RUTAS_ADMIN])
def test_admin_clave_invalida_responde_401(cliente_admin, metodo, ruta, body):
    """Con header `X-Admin-Key` inválido, toda ruta admin responde 401."""
    resp = _invocar(cliente_admin, metodo, ruta, body, headers={"X-Admin-Key": CLAVE_INVALIDA})
    assert resp.status_code == 401


def test_admin_401_antes_de_logica_de_negocio(cliente_admin):
    """Sin clave, un recurso inexistente igual responde 401 (no 404)."""
    resp = cliente_admin.get("/api/admin/libros/no-existe")
    assert resp.status_code == 401


# ── Rutas públicas: no exigen clave ──────────────────────────────────────────

@pytest.mark.parametrize("ruta", ["/api/libros", "/api/libros/libro-x"])
def test_publico_no_exige_clave(cliente_publico, ruta):
    """`GET /api/libros` y `GET /api/libros/{slug}` sin clave no responden 401."""
    resp = cliente_publico.get(ruta)
    assert resp.status_code != 401


def test_publico_sin_clave_no_es_401_aunque_inexista(cliente_publico):
    """Un slug inexistente público responde 404, no 401, sin `X-Admin-Key`."""
    resp = cliente_publico.get("/api/libros/no-existe")
    assert resp.status_code == 404
    assert resp.status_code != 401


# ── La clave nunca aparece en respuestas ni logs ─────────────────────────────

def test_clave_invalida_no_aparece_en_respuesta(cliente_admin, caplog):
    """La clave enviada no se refleja en el cuerpo ni en los logs."""
    with caplog.at_level(logging.DEBUG):
        resp = cliente_admin.get("/api/admin/libros", headers={"X-Admin-Key": CLAVE_INVALIDA})

    assert resp.status_code == 401
    assert CLAVE_INVALIDA not in resp.text
    assert CLAVE_INVALIDA not in caplog.text


def test_clave_valida_no_aparece_en_respuesta_ni_logs(cliente_admin, caplog):
    """La `ADMIN_KEY` real nunca se incluye en respuestas ni registros."""
    clave_real = settings.ADMIN_KEY.get_secret_value()
    with caplog.at_level(logging.DEBUG):
        resp = cliente_admin.get("/api/admin/libros", headers=AUTH_VALIDA)

    assert clave_real not in resp.text
    assert clave_real not in caplog.text
