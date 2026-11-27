"""
tests/test_main_admin.py
────────────────────────
Pruebas TDD de integración sobre la app real de main.py (Criterio B8 y A5):
- Rutas /api/admin/* montadas en main.app (401 sin clave, 201 con clave válida).
- Preflight CORS para http://localhost:5173 y http://localhost:5174.
- Lifespan: fallo claro nombrando MONGODB_URL sin exponer contraseña (A5).
- Lifespan: cerrar_conexiones() se llama al apagar.
- _sanitizar_mensaje: contraseña vacía, URL-encoded, caracteres especiales.
"""
import re
from unittest.mock import AsyncMock, patch, MagicMock
import pytest
from fastapi.testclient import TestClient

from config import settings
from repositories.fake import FakeBookRepository
from routers.admin import get_repo


AUTH_HEADER = {"X-Admin-Key": settings.ADMIN_KEY.get_secret_value()}


@pytest.fixture
def cliente_main():
    """
    TestClient sobre main.app sin lifespan real (sin Mongo ni subproceso MCP).
    Inyecta FakeBookRepository vía dependency_overrides.
    """
    import main

    fake_repo = FakeBookRepository()

    # Parchamos el lifespan completo para evitar conexión a Mongo y MCP.
    # El router ya está montado en app al momento del import; sólo necesitamos
    # suprimir la conexión real y proveer el repo fake.
    with (
        patch.object(main.mcp_manager, "connect", new=AsyncMock()),
        patch.object(main.mcp_manager, "disconnect", new=AsyncMock()),
        patch("main.get_db_async", return_value=MagicMock()),
        patch("main.MongoBookRepository") as mock_repo_cls,
        patch("main.cerrar_conexiones", new=AsyncMock()),
    ):
        mock_repo_cls.return_value.inicializar = AsyncMock()
        main.app.dependency_overrides[get_repo] = lambda: fake_repo
        with TestClient(main.app) as c:
            yield c
        main.app.dependency_overrides.clear()


# ── B8: Autenticación ──────────────────────────────────────────────────────────

def test_main_admin_sin_key_retorna_401(cliente_main):
    """POST /api/admin/libros sin X-Admin-Key en main.app responde 401 (no 404)."""
    resp = cliente_main.post(
        "/api/admin/libros",
        json={"titulo": "T", "autor": "A", "anio": 2024, "fuente_tipo": "primaria"},
    )
    assert resp.status_code == 401


def test_main_admin_con_key_valida_retorna_201(cliente_main):
    """POST /api/admin/libros con X-Admin-Key válida en main.app responde 201."""
    resp = cliente_main.post(
        "/api/admin/libros",
        json={"titulo": "Libro Real", "autor": "Autor", "anio": 2024, "fuente_tipo": "primaria"},
        headers=AUTH_HEADER,
    )
    assert resp.status_code == 201
    datos = resp.json()
    assert "carga_id" in datos
    assert "libro_id" in datos


# ── B8: CORS ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("origin", ["http://localhost:5173", "http://localhost:5174"])
def test_main_cors_preflight_acepta_origenes(cliente_main, origin):
    """El preflight CORS en main.app acepta http://localhost:5173 y http://localhost:5174."""
    resp = cliente_main.options(
        "/api/admin/libros",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "X-Admin-Key,Content-Type",
        },
    )
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == origin


# ── A5: Lifespan robusto ───────────────────────────────────────────────────────

async def test_lifespan_fallo_mongo_nombra_variable_sin_secreto():
    """Si Mongo falla al arrancar, lifespan lanza RuntimeError nombrando MONGODB_URL sin exponer contraseña."""
    import main

    secreto_falso = "SuperSecreto12345"
    url_con_secreto = f"mongodb://admin:{secreto_falso}@localhost:27017"

    with (
        patch.object(main.mcp_manager, "connect", new=AsyncMock()),
        patch.object(main.mcp_manager, "disconnect", new=AsyncMock()),
        patch("main.get_db_async", side_effect=Exception(f"connection failed: {url_con_secreto}")),
        patch("main.settings.MONGODB_URL") as mock_url,
    ):
        mock_url.get_secret_value.return_value = url_con_secreto
        with pytest.raises(RuntimeError) as exc_info:
            async with main.lifespan(main.app):
                pass

    mensaje = str(exc_info.value)
    assert "MONGODB_URL" in mensaje, "El error debe nombrar MONGODB_URL"
    assert secreto_falso not in mensaje, f"El error NO debe contener la contraseña: {secreto_falso}"


async def test_lifespan_fallo_mongo_secreto_no_aparece_en_log(caplog):
    """La contraseña no aparece ni en la excepción ni en ningún registro de log."""
    import logging
    import main

    secreto_falso = "MiContrasenaMuySecreta99"
    url_con_secreto = f"mongodb://admin:{secreto_falso}@localhost:27017"

    with (
        patch.object(main.mcp_manager, "connect", new=AsyncMock()),
        patch.object(main.mcp_manager, "disconnect", new=AsyncMock()),
        patch("main.get_db_async", side_effect=Exception(f"timeout connecting to {url_con_secreto}")),
        patch("main.settings.MONGODB_URL") as mock_url,
        caplog.at_level(logging.ERROR, logger="mcp-backend"),
    ):
        mock_url.get_secret_value.return_value = url_con_secreto
        with pytest.raises(RuntimeError) as exc_info:
            async with main.lifespan(main.app):
                pass

    mensaje = str(exc_info.value)
    logs_completos = caplog.text

    assert secreto_falso not in mensaje, "La contraseña NO debe estar en el mensaje de la excepción"
    assert secreto_falso not in logs_completos, "La contraseña NO debe aparecer en los registros de log"
    assert "MONGODB_URL" in mensaje


async def test_lifespan_cierra_conexiones_al_apagar():
    """Al apagar la app, lifespan llama a cerrar_conexiones()."""
    import main

    mock_cerrar = AsyncMock()
    mock_repo = MagicMock()
    mock_repo.inicializar = AsyncMock()

    with (
        patch.object(main.mcp_manager, "connect", new=AsyncMock()),
        patch.object(main.mcp_manager, "disconnect", new=AsyncMock()),
        patch("main.get_db_async", return_value=MagicMock()),
        patch("main.MongoBookRepository", return_value=mock_repo),
        patch("main.cerrar_conexiones", new=mock_cerrar),
    ):
        async with main.lifespan(main.app):
            pass

    mock_cerrar.assert_awaited_once()


# ── Tests de _sanitizar_mensaje ───────────────────────────────────────────────

class TestSanitizarMensaje:
    """Tests unitarios para main._sanitizar_mensaje (Criterio A5)."""

    def _fn(self, mensaje: str, url: str) -> str:
        import main
        return main._sanitizar_mensaje(mensaje, url)

    def test_contrasena_vacia_deja_mensaje_intacto(self):
        """Con contraseña vacía (mongodb://user:@host), el mensaje no se altera."""
        url = "mongodb://admin:@localhost:27017"
        mensaje = "timeout al conectar con localhost:27017"
        resultado = self._fn(mensaje, url)
        # El mensaje no debe quedar corrupto con '***' intercalados
        assert resultado == mensaje

    def test_contrasena_url_encoded_con_arroba(self):
        """Contraseña con %40 (@ codificado) es sanitizada en sus tres formas."""
        contrasena_real = "pass%40word"           # como aparece en la URL
        contrasena_decoded = "pass@word"           # decodificada
        url = f"mongodb://admin:{contrasena_real}@localhost:27017"
        # El mensaje puede contener la contraseña en cualquiera de las dos formas
        mensaje = f"auth failed for user admin, password={contrasena_decoded} (raw={contrasena_real})"
        resultado = self._fn(mensaje, url)
        assert contrasena_real not in resultado, "La contraseña URL-encoded no debe aparecer"
        assert contrasena_decoded not in resultado, "La contraseña decodificada no debe aparecer"

    def test_contrasena_con_caracteres_especiales(self):
        """Contraseña con :, /, @ sanitiza la forma en la URL y la decodificada."""
        contrasena_real = "s%3Acreta%2F123"       # s:creta/123 codificado
        contrasena_decoded = "s:creta/123"
        url = f"mongodb://user:{contrasena_real}@host:27017"
        mensaje = f"error connecting, tried password s:creta/123 and {contrasena_real}"
        resultado = self._fn(mensaje, url)
        assert contrasena_real not in resultado
        assert contrasena_decoded not in resultado

    def test_contrasena_simple_sanitizada(self):
        """Contraseña simple sin codificación sí se reemplaza."""
        url = "mongodb://admin:SuperSecreto@localhost:27017"
        mensaje = "connection refused (password=SuperSecreto, host=localhost)"
        resultado = self._fn(mensaje, url)
        assert "SuperSecreto" not in resultado
        assert "***" in resultado

    def test_url_completa_en_mensaje_sanitizada(self):
        """Si la URL completa aparece en el mensaje, también se reemplaza."""
        url = "mongodb://admin:clave123@prod.host:27017"
        mensaje = f"failed to connect to {url}, check firewall"
        resultado = self._fn(mensaje, url)
        assert "clave123" not in resultado
        assert "prod.host" not in resultado or "***" in resultado


# ── T8: router público montado en main.app ───────────────────────────────────

def test_main_expone_catalogo_publico_sin_clave(cliente_main):
    """`main.app` monta `GET /api/libros` y responde sin `X-Admin-Key` (no 401)."""
    resp = cliente_main.get("/api/libros")
    assert resp.status_code == 200
    assert resp.status_code != 401
    assert resp.json() == []


def test_main_admin_y_publico_comparten_repositorio(cliente_main):
    """Admin y público comparten el mismo repositorio inyectado vía `get_repo`."""
    import main
    from tests.ayudas import crear_fragmento_db, crear_libro_db, sembrar_libro

    repo = main.app.dependency_overrides[get_repo]()
    sembrar_libro(
        repo,
        crear_libro_db(slug="libro-x", estado="publicado", hash_texto="abc"),
        (crear_fragmento_db(id="libro-x_01", libro_slug="libro-x"),),
    )

    resp = cliente_main.get("/api/libros")

    assert resp.status_code == 200
    slugs = [libro["slug"] for libro in resp.json()]
    assert "libro-x" in slugs
    assert all("hash_texto" not in libro for libro in resp.json())

