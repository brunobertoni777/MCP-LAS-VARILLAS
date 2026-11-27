"""
tests/test_publico.py
─────────────────────
T8 (Parte 03) - Catálogo público de solo lectura (C9/C10/C11).

Cubre:
  - GET /api/libros
  - GET /api/libros/{slug}
  - Cierre C6/C7: publicar desde admin aparece en público; despublicar lo quita.

App FastAPI mínima con `publico_router` y `FakeBookRepository`;
no abre conexiones ni usa MongoDB real. Sin autenticación.
"""
from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from config import settings
from repositories.fake import FakeBookRepository
from routers.admin import router as admin_router
from routers.deps import get_repo
from routers.publico import router as publico_router
from tests.ayudas import crear_fragmento_db, crear_libro_db, sembrar_libro


AUTH = {"X-Admin-Key": settings.ADMIN_KEY.get_secret_value()}


@pytest.fixture
def cliente_publico():
    """App mínima con el router público y un repositorio en memoria."""
    app = FastAPI()
    app.include_router(publico_router)
    repo = FakeBookRepository()
    app.dependency_overrides[get_repo] = lambda: repo
    with TestClient(app) as cliente:
        yield cliente, repo
    app.dependency_overrides.clear()


# ── GET /api/libros ──────────────────────────────────────────────────────────

def test_catalogo_publico_solo_publicados_sin_hash(cliente_publico):
    """El catálogo muestra solo publicados, con `id`, sin `_id` ni `hash_texto`."""
    cliente, repo = cliente_publico
    sembrar_libro(repo, crear_libro_db(slug="borrador", estado="borrador"))
    sembrar_libro(
        repo,
        crear_libro_db(slug="publicado", estado="publicado", hash_texto="abc123"),
        (crear_fragmento_db(id="publicado_01", libro_slug="publicado"),),
    )

    resp = cliente.get("/api/libros")

    assert resp.status_code == 200
    datos = resp.json()
    assert [libro["slug"] for libro in datos] == ["publicado"]
    libro = datos[0]
    assert "id" in libro
    assert "_id" not in libro
    assert "hash_texto" not in libro
    assert libro["estado"] == "publicado"


def test_catalogo_publico_ordena_creado_desc_y_slug_asc(cliente_publico):
    """Orden `creado` descendente; empates por `slug` ascendente."""
    cliente, repo = cliente_publico
    sembrar_libro(
        repo,
        crear_libro_db(
            slug="viejo",
            estado="publicado",
            creado=datetime(2024, 1, 1, tzinfo=timezone.utc),
        ),
    )
    sembrar_libro(
        repo,
        crear_libro_db(
            slug="nuevo",
            estado="publicado",
            creado=datetime(2024, 6, 1, tzinfo=timezone.utc),
        ),
    )
    sembrar_libro(
        repo,
        crear_libro_db(
            slug="libro-b",
            estado="publicado",
            creado=datetime(2024, 3, 1, tzinfo=timezone.utc),
        ),
    )
    sembrar_libro(
        repo,
        crear_libro_db(
            slug="libro-a",
            estado="publicado",
            creado=datetime(2024, 3, 1, tzinfo=timezone.utc),
        ),
    )

    resp = cliente.get("/api/libros")

    assert resp.status_code == 200
    assert [libro["slug"] for libro in resp.json()] == [
        "nuevo",
        "libro-a",
        "libro-b",
        "viejo",
    ]


def test_catalogo_publico_sin_publicados_devuelve_lista_vacia(cliente_publico):
    """Sin libros publicados responde 200 con []."""
    cliente, repo = cliente_publico
    sembrar_libro(repo, crear_libro_db(slug="borrador", estado="borrador"))

    resp = cliente.get("/api/libros")

    assert resp.status_code == 200
    assert resp.json() == []


def test_catalogo_publico_no_requiere_auth(cliente_publico):
    """Sin `X-Admin-Key` no responde 401."""
    cliente, _ = cliente_publico

    resp = cliente.get("/api/libros")

    assert resp.status_code == 200


# ── GET /api/libros/{slug} ───────────────────────────────────────────────────

def test_detalle_publico_publicado_con_fragmentos_ordenados(cliente_publico):
    """Detalle público: `{libro, fragmentos}` por `orden`, sin `_id` ni `hash_texto`."""
    cliente, repo = cliente_publico
    sembrar_libro(
        repo,
        crear_libro_db(slug="libro", estado="publicado", hash_texto="abc123"),
        (
            crear_fragmento_db(id="libro_02", libro_slug="libro", orden=2, contenido="Segundo."),
            crear_fragmento_db(id="libro_01", libro_slug="libro", orden=1, contenido="Primero."),
        ),
    )

    resp = cliente.get("/api/libros/libro")

    assert resp.status_code == 200
    datos = resp.json()
    assert datos["libro"]["slug"] == "libro"
    assert "id" in datos["libro"]
    assert "_id" not in datos["libro"]
    assert "hash_texto" not in datos["libro"]
    assert [f["orden"] for f in datos["fragmentos"]] == [1, 2]
    assert datos["fragmentos"][0]["contenido"] == "Primero."


def test_detalle_publico_borrador_404_generico(cliente_publico):
    """Un borrador responde 404 con `Libro no encontrado.`."""
    cliente, repo = cliente_publico
    sembrar_libro(repo, crear_libro_db(slug="borrador", estado="borrador"))

    resp = cliente.get("/api/libros/borrador")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Libro no encontrado."


def test_detalle_publico_inexistente_404_mismo_detalle(cliente_publico):
    """Un slug inexistente responde 404 con el mismo `detail` genérico."""
    cliente, _ = cliente_publico

    resp = cliente.get("/api/libros/no-existe")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Libro no encontrado."


def test_detalle_publico_no_requiere_auth(cliente_publico):
    """Sin `X-Admin-Key` no responde 401."""
    cliente, repo = cliente_publico
    sembrar_libro(repo, crear_libro_db(slug="libro", estado="publicado"))

    resp = cliente.get("/api/libros/libro")

    assert resp.status_code == 200


# ── Cierre C6/C7: publicar/despublicar desde admin refleja en público ────────

def test_publicar_y_despublicar_desde_admin_refleja_en_catalogo_publico():
    """Publicar un borrador lo muestra en `GET /api/libros`; despublicarlo → 404."""
    app = FastAPI()
    app.include_router(admin_router)
    app.include_router(publico_router)
    repo = FakeBookRepository()
    app.dependency_overrides[get_repo] = lambda: repo
    with TestClient(app) as cliente:
        sembrar_libro(
            repo,
            crear_libro_db(slug="libro", estado="borrador"),
            (crear_fragmento_db(id="libro_01", libro_slug="libro"),),
        )

        assert cliente.get("/api/libros").json() == []

        publicar = cliente.post("/api/admin/libros/libro/publicar", headers=AUTH)
        assert publicar.status_code == 200
        assert [libro["slug"] for libro in cliente.get("/api/libros").json()] == ["libro"]
        assert cliente.get("/api/libros/libro").status_code == 200

        despublicar = cliente.post("/api/admin/libros/libro/despublicar", headers=AUTH)
        assert despublicar.status_code == 200
        assert cliente.get("/api/libros").json() == []
        assert cliente.get("/api/libros/libro").status_code == 404

    app.dependency_overrides.clear()
