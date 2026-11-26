"""
tests/test_auth.py
──────────────────
T1 (Parte 02) — Pruebas de seguridad para autenticación de rutas admin.
Cubre el Criterio B8:
- Petición sin header X-Admin-Key -> 401
- Petición con token vacío -> 401
- Petición con token incorrecto -> 401
- Petición con token válido -> 200 (autorizado)
"""
import pytest
from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient
from config import settings


def _crear_app_de_prueba():
    """Crea una mini app FastAPI protegida con la dependencia validar_admin_key."""
    from auth import validar_admin_key

    app = FastAPI()

    @app.get("/api/admin/recurso-protegido", dependencies=[Depends(validar_admin_key)])
    def ruta_protegida():
        return {"mensaje": "acceso concedido"}

    return app


@pytest.fixture
def cliente():
    app = _crear_app_de_prueba()
    return TestClient(app)


def test_peticion_sin_header_admin_key_retorna_401(cliente):
    """Una petición sin el header X-Admin-Key debe ser rechazada con 401."""
    respuesta = cliente.get("/api/admin/recurso-protegido")
    assert respuesta.status_code == 401
    assert "admin" in respuesta.json()["detail"].lower()


def test_peticion_con_token_vacio_retorna_401(cliente):
    """Una petición con X-Admin-Key vacío debe ser rechazada con 401."""
    respuesta = cliente.get(
        "/api/admin/recurso-protegido",
        headers={"X-Admin-Key": ""}
    )
    assert respuesta.status_code == 401


def test_peticion_con_token_incorrecto_retorna_401(cliente):
    """Una petición con clave incorrecta debe ser rechazada con 401."""
    respuesta = cliente.get(
        "/api/admin/recurso-protegido",
        headers={"X-Admin-Key": "clave_falsa_o_invalida"}
    )
    assert respuesta.status_code == 401


def test_peticion_con_token_correcto_retorna_200(cliente):
    """Una petición con la clave exacta de ADMIN_KEY accede exitosamente (200)."""
    clave_correcta = settings.ADMIN_KEY.get_secret_value()
    respuesta = cliente.get(
        "/api/admin/recurso-protegido",
        headers={"X-Admin-Key": clave_correcta}
    )
    assert respuesta.status_code == 200
    assert respuesta.json() == {"mensaje": "acceso concedido"}
