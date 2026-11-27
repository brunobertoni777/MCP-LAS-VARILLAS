"""
tests/test_admin_fragmentos.py
──────────────────────────────
T5 (Parte 03) — PATCH de fragmentos, merge de tagueo y versionado.

Usa una app FastAPI mínima con `admin_router` y `FakeBookRepository`;
no abre conexiones ni usa MongoDB real.
"""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from config import settings
from models.fragmento import TagueoInfo
from repositories.fake import FakeBookRepository
from routers.admin import get_repo, router as admin_router
from tests.ayudas import crear_fragmento_db, crear_libro_db, sembrar_libro


AUTH = {"X-Admin-Key": settings.ADMIN_KEY.get_secret_value()}
URL = "/api/admin/fragmentos/libro-prueba_01"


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


def _sembrar(repo, *, estado="borrador", version=0, **campos_fragmento):
    """Siembra un libro y su fragmento principal."""
    libro = crear_libro_db(slug="libro-prueba", estado=estado)
    fragmento = crear_fragmento_db(
        id="libro-prueba_01",
        libro_slug="libro-prueba",
        **campos_fragmento,
    )
    sembrar_libro(repo, libro, (fragmento,))
    repo.version = version
    return libro, fragmento


# ── Contenido y campos ────────────────────────────────────────────────────────

def test_patch_contenido_actualiza_fragmento(cliente_admin):
    """PATCH de contenido devuelve 200 y persiste el cambio."""
    cliente, repo = cliente_admin
    _sembrar(repo, contenido="Texto original", tags=["original"])

    resp = cliente.patch(URL, json={"contenido": "Texto nuevo"}, headers=AUTH)

    assert resp.status_code == 200
    datos = resp.json()
    assert datos["fragmento"]["contenido"] == "Texto nuevo"
    assert datos["fragmento"]["tags"] == ["original"]
    assert datos["version"] == 0
    assert repo.fragmentos["libro-prueba_01"].contenido == "Texto nuevo"


def test_patch_tags_normaliza_y_marca_manual(cliente_admin):
    """Los tags se normalizan y fuerzan tagueo.origen='manual'."""
    cliente, repo = cliente_admin
    _sembrar(repo, tags=["viejo"])

    resp = cliente.patch(
        URL,
        json={"tags": ["Ferrocarril", "estación"]},
        headers=AUTH,
    )

    assert resp.status_code == 200
    fragmento = resp.json()["fragmento"]
    assert fragmento["tags"] == ["ferrocarril", "estacion"]
    assert fragmento["tagueo"]["origen"] == "manual"


def test_patch_tags_vacios_limpia(cliente_admin):
    """`tags: []` limpia la lista y también marca origen manual."""
    cliente, repo = cliente_admin
    _sembrar(repo, tags=["viejo"])

    resp = cliente.patch(URL, json={"tags": []}, headers=AUTH)

    assert resp.status_code == 200
    fragmento = resp.json()["fragmento"]
    assert fragmento["tags"] == []
    assert fragmento["tagueo"]["origen"] == "manual"


def test_patch_metadata_reemplaza(cliente_admin):
    """`metadata` reemplaza el diccionario completo."""
    cliente, repo = cliente_admin
    _sembrar(repo, metadata={"a": 1, "b": 2})

    resp = cliente.patch(URL, json={"metadata": {"c": 3}}, headers=AUTH)

    assert resp.status_code == 200
    assert resp.json()["fragmento"]["metadata"] == {"c": 3}


def test_patch_metadata_vacia_limpia(cliente_admin):
    """`metadata: {}` limpia la metadata."""
    cliente, repo = cliente_admin
    _sembrar(repo, metadata={"a": 1})

    resp = cliente.patch(URL, json={"metadata": {}}, headers=AUTH)

    assert resp.status_code == 200
    assert resp.json()["fragmento"]["metadata"] == {}


def test_patch_titulo_y_seccion_reemplazan_y_limpian(cliente_admin):
    """`titulo` y `seccion` reemplazan; `""` limpia."""
    cliente, repo = cliente_admin
    _sembrar(repo, titulo="Original", seccion="I")

    resp = cliente.patch(
        URL,
        json={"titulo": "Nuevo", "seccion": "II"},
        headers=AUTH,
    )
    assert resp.status_code == 200
    fragmento = resp.json()["fragmento"]
    assert fragmento["titulo"] == "Nuevo"
    assert fragmento["seccion"] == "II"

    resp = cliente.patch(URL, json={"titulo": "", "seccion": ""}, headers=AUTH)
    assert resp.status_code == 200
    fragmento = resp.json()["fragmento"]
    assert fragmento["titulo"] == ""
    assert fragmento["seccion"] == ""


def test_patch_tagueo_revisado_conserva_origen(cliente_admin):
    """`tagueo.revisado` cambia solo `revisado`."""
    cliente, repo = cliente_admin
    _sembrar(repo)

    resp = cliente.patch(URL, json={"tagueo": {"revisado": True}}, headers=AUTH)

    assert resp.status_code == 200
    tagueo = resp.json()["fragmento"]["tagueo"]
    assert tagueo["revisado"] is True
    assert tagueo["origen"] == "automatico"


def test_patch_tagueo_origen_conserva_revisado(cliente_admin):
    """`tagueo.origen` cambia solo `origen`."""
    cliente, repo = cliente_admin
    _sembrar(repo, tagueo=TagueoInfo(origen="automatico", revisado=True))

    resp = cliente.patch(URL, json={"tagueo": {"origen": "manual"}}, headers=AUTH)

    assert resp.status_code == 200
    tagueo = resp.json()["fragmento"]["tagueo"]
    assert tagueo["origen"] == "manual"
    assert tagueo["revisado"] is True


def test_patch_tags_y_tagueo_origen_manual_gana(cliente_admin):
    """Si se envían tags, `origen='manual'` gana sobre el tagueo del body."""
    cliente, repo = cliente_admin
    _sembrar(repo)

    resp = cliente.patch(
        URL,
        json={
            "tags": ["x"],
            "tagueo": {"origen": "automatico", "revisado": True},
        },
        headers=AUTH,
    )

    assert resp.status_code == 200
    tagueo = resp.json()["fragmento"]["tagueo"]
    assert tagueo["origen"] == "manual"
    assert tagueo["revisado"] is True


# ── Versionado ────────────────────────────────────────────────────────────────

def test_patch_borrador_no_cambia_version(cliente_admin):
    """Un cambio real en un borrador no incrementa la versión."""
    cliente, repo = cliente_admin
    _sembrar(repo, estado="borrador", version=5, contenido="Original")

    resp = cliente.patch(URL, json={"contenido": "Nuevo"}, headers=AUTH)

    assert resp.status_code == 200
    assert resp.json()["version"] == 5
    assert repo.version == 5


def test_patch_publicado_con_cambio_incrementa_version(cliente_admin):
    """Un cambio real en un publicado incrementa la versión en 1."""
    cliente, repo = cliente_admin
    _sembrar(repo, estado="publicado", version=5, contenido="Original")

    resp = cliente.patch(URL, json={"contenido": "Nuevo"}, headers=AUTH)

    assert resp.status_code == 200
    assert resp.json()["version"] == 6
    assert repo.version == 6


def test_patch_publicado_sin_cambios_no_incrementa_version(cliente_admin):
    """Un no-op en un publicado no incrementa la versión."""
    cliente, repo = cliente_admin
    _sembrar(repo, estado="publicado", version=5, contenido="Original")

    resp = cliente.patch(URL, json={"contenido": "Original"}, headers=AUTH)

    assert resp.status_code == 200
    assert resp.json()["version"] == 5
    assert repo.version == 5


# ── Errores ───────────────────────────────────────────────────────────────────

def test_patch_fragmento_inexistente_404(cliente_admin):
    """Un fragmento inexistente responde 404."""
    cliente, _ = cliente_admin

    resp = cliente.patch(
        "/api/admin/fragmentos/no-existe",
        json={"contenido": "Nuevo"},
        headers=AUTH,
    )

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Fragmento no encontrado."


def test_patch_fragmento_huerfano_404(cliente_admin):
    """Un fragmento cuyo libro no existe responde 404."""
    cliente, repo = cliente_admin
    repo.fragmentos["huerfano_01"] = crear_fragmento_db(
        id="huerfano_01",
        libro_slug="libro-inexistente",
    )

    resp = cliente.patch(
        "/api/admin/fragmentos/huerfano_01",
        json={"contenido": "Nuevo"},
        headers=AUTH,
    )

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Fragmento no encontrado."


def test_patch_body_vacio_422(cliente_admin):
    """Un body sin campos editables responde 422."""
    cliente, repo = cliente_admin
    _sembrar(repo)

    resp = cliente.patch(URL, json={}, headers=AUTH)

    assert resp.status_code == 422


def test_patch_contenido_vacio_422(cliente_admin):
    """`contenido: ""` responde 422."""
    cliente, repo = cliente_admin
    _sembrar(repo)

    resp = cliente.patch(URL, json={"contenido": ""}, headers=AUTH)

    assert resp.status_code == 422


def test_patch_tagueo_vacio_422(cliente_admin):
    """`tagueo: {}` responde 422."""
    cliente, repo = cliente_admin
    _sembrar(repo)

    resp = cliente.patch(URL, json={"tagueo": {}}, headers=AUTH)

    assert resp.status_code == 422


@pytest.mark.parametrize(
    "body",
    [
        {"contenido": 123},
        {"tags": "no-lista"},
        {"contenido": None, "titulo": "Nuevo"},
    ],
)
def test_patch_tipos_invalidos_422(cliente_admin, body):
    """Tipos inválidos o nulls explícitos responden 422."""
    cliente, repo = cliente_admin
    _sembrar(repo)

    resp = cliente.patch(URL, json=body, headers=AUTH)

    assert resp.status_code == 422
