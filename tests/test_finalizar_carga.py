"""
tests/test_finalizar_carga.py
─────────────────────────────
T6 (Parte 02) — Pruebas TDD para POST /api/admin/cargas/{carga_id}/finalizar.
Cubre los Criterios B4 y B7:
  - B4a: Partes incompletas → 400, sin fragmentos.
  - B4b: Hash SHA-256 inválido → 400, sin fragmentos.
  - B4c: Hash duplicado (ya pertenece a otro libro) → 409 Conflict.
  - B4d: Finalización exitosa → ensambla, fragmenta, persiste, elimina carga.
  - B7:  Si el tagger falla, la carga igual finaliza con aviso en metadata.
"""
import hashlib
from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from config import settings
from models.libro import LibroDB
from repositories.fake import FakeBookRepository


# ── Helpers ────────────────────────────────────────────────────────────────────

AUTH_HEADER = {"X-Admin-Key": settings.ADMIN_KEY.get_secret_value()}

LIBRO_BASE = dict(
    slug="debates-origen",
    titulo="Debates sobre el Origen",
    autor="Historiador",
    anio=2024,
    fuente_tipo="primaria",
)

# Texto lo suficientemente largo para generar ≥1 fragmento real (>800 chars).
TEXTO_PARTE_1 = (
    "# Capítulo I\n\n"
    + "Este es el primer párrafo del capítulo inicial del libro de pruebas. "
    * 15
    + "\n\n"
    + "Segundo párrafo con más contenido relevante para superar el mínimo de fragmentación. "
    * 10
)
TEXTO_PARTE_2 = (
    "# Capítulo II\n\n"
    + "Continuación del libro con el segundo capítulo y sus párrafos de relleno. "
    * 15
)

TEXTO_COMPLETO = TEXTO_PARTE_1 + TEXTO_PARTE_2
HASH_VALIDO = hashlib.sha256(TEXTO_COMPLETO.encode("utf-8")).hexdigest()


def _make_app(repo: FakeBookRepository) -> FastAPI:
    """Crea una app FastAPI con el router admin y el repositorio fake inyectado."""
    from routers.admin import router as admin_router, get_repo

    app = FastAPI()
    app.include_router(admin_router)
    app.dependency_overrides[get_repo] = lambda: repo
    return app


def _crear_libro_con_carga(cliente: TestClient) -> tuple[str, str]:
    """
    Crea un libro borrador y devuelve (slug, carga_id).
    Sube las dos partes completas listas para finalizar.
    """
    resp = cliente.post("/api/admin/libros", json=LIBRO_BASE, headers=AUTH_HEADER)
    assert resp.status_code == 201
    datos = resp.json()
    carga_id = datos["carga_id"]

    # Subir parte 1
    resp1 = cliente.put(
        f"/api/admin/cargas/{carga_id}/partes/1",
        json={"total": 2, "texto": TEXTO_PARTE_1},
        headers=AUTH_HEADER,
    )
    assert resp1.status_code == 200

    # Subir parte 2
    resp2 = cliente.put(
        f"/api/admin/cargas/{carga_id}/partes/2",
        json={"total": 2, "texto": TEXTO_PARTE_2},
        headers=AUTH_HEADER,
    )
    assert resp2.status_code == 200

    return datos["slug"], carga_id


# ── Fixtures ───────────────────────────────────────────────────────────────────

@pytest.fixture
def repo():
    return FakeBookRepository()


@pytest.fixture
def cliente(repo):
    return TestClient(_make_app(repo))


# ── Tests ──────────────────────────────────────────────────────────────────────

class TestFinalizarCargaPartes:
    """B4a — Partes incompletas rechazan con 400 y no crean fragmentos."""

    def test_faltan_partes_retorna_400(self, repo, cliente):
        """Si sólo se recibió la parte 1 de 3, finalizar devuelve 400."""
        # Crear libro
        resp = cliente.post("/api/admin/libros", json=LIBRO_BASE, headers=AUTH_HEADER)
        carga_id = resp.json()["carga_id"]

        # Subir sólo parte 1 y 3 (falta la 2)
        cliente.put(
            f"/api/admin/cargas/{carga_id}/partes/1",
            json={"total": 3, "texto": "Parte uno."},
            headers=AUTH_HEADER,
        )
        cliente.put(
            f"/api/admin/cargas/{carga_id}/partes/3",
            json={"total": 3, "texto": "Parte tres."},
            headers=AUTH_HEADER,
        )

        hash_cualquiera = "a" * 64
        resp_fin = cliente.post(
            f"/api/admin/cargas/{carga_id}/finalizar",
            json={"hash_sha256": hash_cualquiera},
            headers=AUTH_HEADER,
        )

        assert resp_fin.status_code == 400
        assert "falt" in resp_fin.json()["detail"].lower()  # "faltan" / "faltante/s"
        # No se crearon fragmentos
        assert len(repo.fragmentos) == 0

    def test_carga_inexistente_retorna_404(self, cliente):
        """Finalizar una carga que no existe devuelve 404."""
        resp = cliente.post(
            "/api/admin/cargas/no-existe-abc/finalizar",
            json={"hash_sha256": "b" * 64},
            headers=AUTH_HEADER,
        )
        assert resp.status_code == 404


class TestFinalizarCargaHash:
    """B4b — Hash SHA-256 incorrecto rechaza con 400 sin crear fragmentos."""

    def test_hash_invalido_retorna_400(self, repo, cliente):
        """Si el hash enviado no coincide con el del texto ensamblado, responde 400."""
        slug, carga_id = _crear_libro_con_carga(cliente)

        hash_incorrecto = "f" * 64  # Distinto al real
        resp = cliente.post(
            f"/api/admin/cargas/{carga_id}/finalizar",
            json={"hash_sha256": hash_incorrecto},
            headers=AUTH_HEADER,
        )

        assert resp.status_code == 400
        assert "hash" in resp.json()["detail"].lower()
        # El libro no debe tener hash_texto ni fragmentos
        assert repo.libros[slug].hash_texto is None
        assert len(repo.fragmentos) == 0

    def test_hash_correcto_acepta(self, repo, cliente):
        """Control: el hash correcto sí es aceptado (smoke test de integración)."""
        slug, carga_id = _crear_libro_con_carga(cliente)

        resp = cliente.post(
            f"/api/admin/cargas/{carga_id}/finalizar",
            json={"hash_sha256": HASH_VALIDO},
            headers=AUTH_HEADER,
        )

        assert resp.status_code == 200
        datos = resp.json()
        assert datos["ok"] is True
        assert datos["slug"] == slug
        assert datos["fragmentos_creados"] >= 1


class TestFinalizarCargaDuplicado:
    """B4c — Hash duplicado rechaza con 409 Conflict indicando título y slug."""

    def test_hash_duplicado_retorna_409(self, repo, cliente):
        """Si ya existe un libro con ese hash_texto, responde 409 con título y slug."""
        # Precondición: libro existente con el mismo hash
        libro_existente = LibroDB(
            _id="aabbcc112233445566778899",
            slug="libro-existente",
            titulo="Libro Ya Existente",
            autor="Autor Previo",
            anio=2020,
            fuente_tipo="secundaria",
            hash_texto=HASH_VALIDO,
            creado=datetime.now(timezone.utc),
        )
        repo.libros["libro-existente"] = libro_existente

        slug, carga_id = _crear_libro_con_carga(cliente)

        resp = cliente.post(
            f"/api/admin/cargas/{carga_id}/finalizar",
            json={"hash_sha256": HASH_VALIDO},
            headers=AUTH_HEADER,
        )

        assert resp.status_code == 409
        detalle = resp.json()["detail"]
        # El detalle debe mencionar el título y slug del libro duplicado
        assert "libro-existente" in detalle or "Libro Ya Existente" in detalle
        # No se crearon fragmentos para el libro nuevo
        assert not any(
            f.libro_slug == slug for f in repo.fragmentos.values()
        )


class TestFinalizarCargaExitosa:
    """B4d + B7 — Finalización completa con persistencia y tagueo resiliente."""

    def test_finalizacion_exitosa_persiste_fragmentos(self, repo, cliente):
        """Éxito: ensambla texto, calcula hash, fragmenta y persiste en el repo."""
        slug, carga_id = _crear_libro_con_carga(cliente)

        resp = cliente.post(
            f"/api/admin/cargas/{carga_id}/finalizar",
            json={"hash_sha256": HASH_VALIDO},
            headers=AUTH_HEADER,
        )

        assert resp.status_code == 200
        datos = resp.json()
        assert datos["ok"] is True
        assert datos["slug"] == slug
        assert datos["fragmentos_creados"] >= 1

        # El hash queda guardado en el libro
        assert repo.libros[slug].hash_texto == HASH_VALIDO

        # Los fragmentos existen en el repositorio
        frags = [f for f in repo.fragmentos.values() if f.libro_slug == slug]
        assert len(frags) == datos["fragmentos_creados"]
        # Todos tienen orden correlativo empezando en 1
        ordenes = sorted(f.orden for f in frags)
        assert ordenes == list(range(1, len(frags) + 1))

    def test_carga_se_elimina_tras_finalizar(self, repo, cliente):
        """Tras una finalización exitosa, la sesión de carga debe eliminarse."""
        slug, carga_id = _crear_libro_con_carga(cliente)

        cliente.post(
            f"/api/admin/cargas/{carga_id}/finalizar",
            json={"hash_sha256": HASH_VALIDO},
            headers=AUTH_HEADER,
        )

        # La carga ya no debe existir en el repositorio
        assert carga_id not in repo.cargas

    def test_tagger_que_falla_no_cancela_la_carga(self, repo):
        """B7: Si el tagger lanza excepción, la carga finaliza igual con aviso."""
        from services.tagger import Tagger
        from models.fragmento import FragmentoDB
        from models.libro import LibroDB as LibroDBModel

        class TaggerRoto:
            nombre = "roto"

            async def sugerir(self, fragmento: FragmentoDB, libro: LibroDBModel) -> dict:
                raise RuntimeError("Fallo simulado de red en el tagger")

        # Inyectamos el tagger roto directamente en el endpoint
        import routers.admin as admin_mod
        tagger_original = getattr(admin_mod, "_tagger_activo", None)
        admin_mod._tagger_activo = TaggerRoto()

        try:
            cliente_local = TestClient(_make_app(repo))
            slug, carga_id = _crear_libro_con_carga(cliente_local)

            resp = cliente_local.post(
                f"/api/admin/cargas/{carga_id}/finalizar",
                json={"hash_sha256": HASH_VALIDO},
                headers=AUTH_HEADER,
            )

            assert resp.status_code == 200
            datos = resp.json()
            assert datos["ok"] is True
            assert datos["fragmentos_creados"] >= 1

            # Al menos un fragmento debe tener aviso de tagueo en metadata
            frags = [f for f in repo.fragmentos.values() if f.libro_slug == slug]
            assert any("aviso_tagueo" in f.metadata for f in frags)
        finally:
            # Restaurar tagger original
            if tagger_original is not None:
                admin_mod._tagger_activo = tagger_original
            else:
                admin_mod._tagger_activo = None
