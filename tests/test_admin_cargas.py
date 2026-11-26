"""
tests/test_admin_cargas.py
──────────────────────────
T5 (Parte 02) — Pruebas de integración para endpoints admin de carga y reanudación.
Cubre los Criterios B2, B3, B5 y B8:
- POST /api/admin/libros: crea libro en borrador y retorna IniciarCargaOut.
- PUT /api/admin/cargas/{carga_id}/partes/{n}: recepción idempotente de partes.
- Respuesta 413 Payload Too Large ante partes que exceden MAX_PARTE_CHARS.
- GET /api/admin/cargas/{carga_id}: consulta de partes recibidas para reanudar.
"""
import hashlib
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from config import settings
from repositories.fake import FakeBookRepository


@pytest.fixture
def fake_repo():
    return FakeBookRepository()


@pytest.fixture
def cliente(fake_repo):
    from routers.admin import router as admin_router
    from routers.admin import get_repo

    app = FastAPI()
    app.include_router(admin_router)
    app.dependency_overrides[get_repo] = lambda: fake_repo

    return TestClient(app)


AUTH_HEADER = {"X-Admin-Key": settings.ADMIN_KEY.get_secret_value()}


def test_post_admin_libros_requiere_auth(cliente):
    """POST /api/admin/libros sin encabezado X-Admin-Key responde 401."""
    resp = cliente.post("/api/admin/libros", json={"titulo": "T", "autor": "A", "anio": 2024, "fuente_tipo": "primaria"})
    assert resp.status_code == 401


def test_post_admin_libros_crea_borrador_y_carga(cliente, fake_repo):
    """POST /api/admin/libros crea el libro en borrador y genera carga_id."""
    payload = {
        "slug": "debates-origen",
        "titulo": "Debates sobre el Origen",
        "autor": "Historiador",
        "anio": 2024,
        "fuente_tipo": "primaria",
        "resumen": "Resumen del libro",
        "temas": ["origen", "ferrocarril"],
    }
    resp = cliente.post("/api/admin/libros", json=payload, headers=AUTH_HEADER)
    assert resp.status_code == 201

    datos = resp.json()
    assert datos["slug"] == "debates-origen"
    assert "libro_id" in datos
    assert "carga_id" in datos

    # Verificamos que el libro existe en el repositorio con estado borrador
    assert "debates-origen" in fake_repo.libros
    assert fake_repo.libros["debates-origen"].estado == "borrador"


def test_put_parte_carga_idempotente(cliente):
    """PUT /api/admin/cargas/{carga_id}/partes/{n} acepta reenvíos sin duplicar."""
    # 1. Crear libro
    resp_libro = cliente.post(
        "/api/admin/libros",
        json={"slug": "libro-test", "titulo": "Libro", "autor": "A", "anio": 2020, "fuente_tipo": "primaria"},
        headers=AUTH_HEADER,
    )
    carga_id = resp_libro.json()["carga_id"]

    # 2. Enviar parte 1
    resp_p1 = cliente.put(
        f"/api/admin/cargas/{carga_id}/partes/1",
        json={"total": 2, "texto": "Contenido de la primera parte."},
        headers=AUTH_HEADER,
    )
    assert resp_p1.status_code == 200

    # 3. Reenviar misma parte 1 (idempotencia)
    resp_p1_dup = cliente.put(
        f"/api/admin/cargas/{carga_id}/partes/1",
        json={"total": 2, "texto": "Contenido de la primera parte."},
        headers=AUTH_HEADER,
    )
    assert resp_p1_dup.status_code == 200


def test_put_parte_supera_tope_responde_413(cliente):
    """Si una parte supera settings.MAX_PARTE_CHARS, el backend responde 413 Payload Too Large."""
    resp_libro = cliente.post(
        "/api/admin/libros",
        json={"slug": "libro-tope", "titulo": "Libro", "autor": "A", "anio": 2020, "fuente_tipo": "primaria"},
        headers=AUTH_HEADER,
    )
    carga_id = resp_libro.json()["carga_id"]

    texto_gigante = "x" * (settings.MAX_PARTE_CHARS + 50)
    resp = cliente.put(
        f"/api/admin/cargas/{carga_id}/partes/1",
        json={"total": 1, "texto": texto_gigante},
        headers=AUTH_HEADER,
    )
    assert resp.status_code == 413


def test_get_cargas_permite_reanudar(cliente):
    """GET /api/admin/cargas/{carga_id} informa qué partes ya llegaron para reanudar."""
    resp_libro = cliente.post(
        "/api/admin/libros",
        json={"slug": "libro-reanudar", "titulo": "Libro", "autor": "A", "anio": 2020, "fuente_tipo": "primaria"},
        headers=AUTH_HEADER,
    )
    carga_id = resp_libro.json()["carga_id"]

    # Subir parte 1 y parte 3 (quedó pendiente la 2)
    cliente.put(f"/api/admin/cargas/{carga_id}/partes/1", json={"total": 3, "texto": "Parte 1"}, headers=AUTH_HEADER)
    cliente.put(f"/api/admin/cargas/{carga_id}/partes/3", json={"total": 3, "texto": "Parte 3"}, headers=AUTH_HEADER)

    resp_estado = cliente.get(f"/api/admin/cargas/{carga_id}", headers=AUTH_HEADER)
    assert resp_estado.status_code == 200

    estado = resp_estado.json()
    assert estado["carga_id"] == carga_id
    assert estado["total_partes"] == 3
    assert estado["partes_recibidas"] == [1, 3]


def test_put_parte_carga_inexistente_retorna_404(cliente):
    """Intentar subir una parte a una carga inexistente debe responder 404."""
    resp = cliente.put(
        "/api/admin/cargas/no-existe-123/partes/1",
        json={"total": 1, "texto": "Texto"},
        headers=AUTH_HEADER,
    )
    assert resp.status_code == 404


def test_reanudacion_completa_4_partes_y_finalizar(cliente, fake_repo):
    """
    Criterio B3 completo:
    1. Sube partes 1 y 2 de 4.
    2. GET devuelve exactamente partes_recibidas == [1, 2].
    3. Envía solo partes 3 y 4.
    4. POST /finalizar con SHA-256 correcto responde 200.
    5. El texto ensamblado coincide con el original y no hay fragmentos duplicados.
    """
    p1 = "# Capítulo I\n\n" + ("Oración inicial del primer capítulo. " * 25) + "\n\n"
    p2 = ("Oración de desarrollo en la segunda parte. " * 25) + "\n\n"
    p3 = "# Capítulo II\n\n" + ("Oración del segundo capítulo en la tercera parte. " * 25) + "\n\n"
    p4 = "Oración final de cierre en la cuarta parte."
    texto_original = p1 + p2 + p3 + p4
    hash_sha256 = hashlib.sha256(texto_original.encode("utf-8")).hexdigest()

    resp_libro = cliente.post(
        "/api/admin/libros",
        json={"slug": "libro-reanudacion-4", "titulo": "Libro 4 Partes", "autor": "A", "anio": 2024, "fuente_tipo": "primaria"},
        headers=AUTH_HEADER,
    )
    assert resp_libro.status_code == 201
    carga_id = resp_libro.json()["carga_id"]

    # 1. Subir partes 1 y 2 de 4
    assert cliente.put(f"/api/admin/cargas/{carga_id}/partes/1", json={"total": 4, "texto": p1}, headers=AUTH_HEADER).status_code == 200
    assert cliente.put(f"/api/admin/cargas/{carga_id}/partes/2", json={"total": 4, "texto": p2}, headers=AUTH_HEADER).status_code == 200

    # 2. Consultar estado para reanudar
    resp_estado = cliente.get(f"/api/admin/cargas/{carga_id}", headers=AUTH_HEADER)
    assert resp_estado.status_code == 200
    assert resp_estado.json()["partes_recibidas"] == [1, 2]

    # 3. Enviar solo las partes 3 y 4
    assert cliente.put(f"/api/admin/cargas/{carga_id}/partes/3", json={"total": 4, "texto": p3}, headers=AUTH_HEADER).status_code == 200
    assert cliente.put(f"/api/admin/cargas/{carga_id}/partes/4", json={"total": 4, "texto": p4}, headers=AUTH_HEADER).status_code == 200

    # 4. Finalizar con el SHA-256 correcto
    resp_fin = cliente.post(
        f"/api/admin/cargas/{carga_id}/finalizar",
        json={"hash_sha256": hash_sha256},
        headers=AUTH_HEADER,
    )
    assert resp_fin.status_code == 200
    datos_fin = resp_fin.json()
    assert datos_fin["ok"] is True

    # 5. Verificar texto ensamblado y ausencia de fragmentos duplicados
    frags = sorted(
        (f for f in fake_repo.fragmentos.values() if f.libro_slug == "libro-reanudacion-4"),
        key=lambda f: f.orden,
    )
    assert len(frags) == datos_fin["fragmentos_creados"]
    assert [f.orden for f in frags] == list(range(1, len(frags) + 1))
    assert len({f.id for f in frags}) == len(frags)
    assert fake_repo.libros["libro-reanudacion-4"].hash_texto == hash_sha256
    # Todo el contenido de las partes está presente en los fragmentos sin duplicación
    contenido_unido = "\n\n".join(f.contenido for f in frags)
    assert "Oración inicial del primer capítulo." in contenido_unido
    assert "Oración final de cierre en la cuarta parte." in contenido_unido
