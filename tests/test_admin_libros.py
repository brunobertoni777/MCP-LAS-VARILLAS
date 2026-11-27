"""
tests/test_admin_libros.py
──────────────────────────
T4 (Parte 03) — Lectura administrativa de libros.

Cubre:
  - GET /api/admin/libros
  - GET /api/admin/libros/{slug}

Usa una app FastAPI mínima con `admin_router` y `FakeBookRepository`;
no abre conexiones ni usa MongoDB real.
"""
from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from config import settings
from repositories.fake import FakeBookRepository
from routers.admin import get_repo, router as admin_router
from tests.ayudas import crear_fragmento_db, crear_libro_db, sembrar_libro


AUTH = {"X-Admin-Key": settings.ADMIN_KEY.get_secret_value()}


@pytest.fixture
def cliente_admin():
    """App mínima con el router admin y un repositorio en memoria."""
    app = FastAPI()
    app.include_router(admin_router)
    repo = FakeBookRepository()
    app.dependency_overrides[get_repo] = lambda: repo
    with TestClient(app) as cliente:
        yield cliente, repo
    app.dependency_overrides.clear()


# ── GET /api/admin/libros ─────────────────────────────────────────────────────

def test_listar_libros_incluye_borradores_y_publicados(cliente_admin):
    """El listado admin muestra ambos estados y los campos administrativos."""
    cliente, repo = cliente_admin
    sembrar_libro(
        repo,
        crear_libro_db(slug="libro-borrador", estado="borrador", hash_texto=None),
    )
    sembrar_libro(
        repo,
        crear_libro_db(slug="libro-publicado", estado="publicado", hash_texto="abc123"),
    )

    resp = cliente.get("/api/admin/libros", headers=AUTH)

    assert resp.status_code == 200
    datos = resp.json()
    assert {libro["slug"] for libro in datos} == {
        "libro-borrador",
        "libro-publicado",
    }
    por_slug = {libro["slug"]: libro for libro in datos}
    assert por_slug["libro-borrador"]["hash_texto"] is None
    assert por_slug["libro-publicado"]["hash_texto"] == "abc123"
    for libro in datos:
        assert "id" in libro
        assert "_id" not in libro
        assert "estado" in libro
        assert "creado" in libro


def test_listar_libros_ordena_creado_desc_y_slug_asc(cliente_admin):
    """Orden: creado descendente; empates por slug ascendente."""
    cliente, repo = cliente_admin
    sembrar_libro(
        repo,
        crear_libro_db(
            slug="libro-viejo",
            creado=datetime(2024, 1, 1, tzinfo=timezone.utc),
        ),
    )
    sembrar_libro(
        repo,
        crear_libro_db(
            slug="libro-nuevo",
            creado=datetime(2024, 6, 1, tzinfo=timezone.utc),
        ),
    )
    sembrar_libro(
        repo,
        crear_libro_db(
            slug="libro-b",
            creado=datetime(2024, 3, 1, tzinfo=timezone.utc),
        ),
    )
    sembrar_libro(
        repo,
        crear_libro_db(
            slug="libro-a",
            creado=datetime(2024, 3, 1, tzinfo=timezone.utc),
        ),
    )

    resp = cliente.get("/api/admin/libros", headers=AUTH)

    assert resp.status_code == 200
    assert [libro["slug"] for libro in resp.json()] == [
        "libro-nuevo",
        "libro-a",
        "libro-b",
        "libro-viejo",
    ]


def test_listar_libros_sin_datos_devuelve_lista_vacia(cliente_admin):
    """Sin libros, el listado devuelve []."""
    cliente, _ = cliente_admin

    resp = cliente.get("/api/admin/libros", headers=AUTH)

    assert resp.status_code == 200
    assert resp.json() == []


# ── GET /api/admin/libros/{slug} ──────────────────────────────────────────────

def test_detalle_admin_incluye_libro_y_fragmentos_ordenados(cliente_admin):
    """El detalle devuelve el libro y sus fragmentos ordenados por `orden`."""
    cliente, repo = cliente_admin
    libro = crear_libro_db(
        slug="libro-detalle",
        estado="borrador",
        hash_texto=None,
    )
    fragmento_2 = crear_fragmento_db(
        id="libro-detalle_02",
        libro_slug="libro-detalle",
        orden=2,
        contenido="Segundo fragmento.",
    )
    fragmento_1 = crear_fragmento_db(
        id="libro-detalle_01",
        libro_slug="libro-detalle",
        orden=1,
        contenido="Primer fragmento.",
    )
    sembrar_libro(repo, libro, (fragmento_2, fragmento_1))

    resp = cliente.get("/api/admin/libros/libro-detalle", headers=AUTH)

    assert resp.status_code == 200
    datos = resp.json()
    assert datos["libro"]["slug"] == "libro-detalle"
    assert datos["libro"]["hash_texto"] is None
    assert "id" in datos["libro"]
    assert "_id" not in datos["libro"]
    assert [fragmento["orden"] for fragmento in datos["fragmentos"]] == [1, 2]
    assert datos["fragmentos"][0]["contenido"] == "Primer fragmento."


def test_detalle_admin_borrador_es_visible(cliente_admin):
    """Un libro en borrador es visible desde el backoffice."""
    cliente, repo = cliente_admin
    sembrar_libro(
        repo,
        crear_libro_db(slug="libro-borrador", estado="borrador"),
    )

    resp = cliente.get("/api/admin/libros/libro-borrador", headers=AUTH)

    assert resp.status_code == 200
    assert resp.json()["libro"]["estado"] == "borrador"


def test_detalle_admin_inexistente_devuelve_404(cliente_admin):
    """Un slug inexistente responde 404 con el detalle genérico."""
    cliente, _ = cliente_admin

    resp = cliente.get("/api/admin/libros/no-existe", headers=AUTH)

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Libro no encontrado."
