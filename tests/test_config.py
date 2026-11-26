"""
tests/test_config.py
────────────────────
T2 — Verificación del módulo de configuración (pydantic-settings).

Cubre el criterio A5 de spec.md:
  - Carga exitosa con variables obligatorias presentes.
  - CORS_ORIGINS por defecto incluye los puertos 5173 y 5174.
  - Falla con error claro si falta MONGODB_URL o MONGODB_DB.
  - ADMIN_KEY y contraseña de MONGODB_URL nunca aparecen en texto plano
    en repr / str / model_dump_json.

TDD: estos tests deben FALLAR antes de reescribir config.py.
"""
import pytest
from pydantic import ValidationError
from pydantic_settings import SettingsConfigDict


# ──────────────────────────────────────────────────────────────────────────────
# Helper: crea Settings aislado de .env y de las variables de entorno reales.
# Usa settings_customise_sources para aceptar SOLO los kwargs del constructor.
# ──────────────────────────────────────────────────────────────────────────────

def make_settings(**kwargs):
    """
    Instancia Settings usando ÚNICAMENTE los kwargs proporcionados,
    sin leer .env ni variables de entorno del sistema.
    Ideal para tests de validación y seguridad.
    """
    from config import Settings

    class _TestSettings(Settings):
        model_config = SettingsConfigDict(env_file=None, extra="ignore")

        @classmethod
        def settings_customise_sources(
            cls, settings_cls, init_settings,
            env_settings, dotenv_settings, file_secret_settings,
        ):
            # Solo se usa lo que se pasa explícitamente al constructor
            return (init_settings,)

    return _TestSettings(**kwargs)


# Variables obligatorias mínimas para los tests positivos
VARS_MINIMAS = {
    "MONGODB_URL": "mongodb://localhost:27017",
    "MONGODB_DB":  "test_db",
    "ADMIN_KEY":   "clave_de_prueba_segura",
}


# ──────────────────────────────────────────────────────────────────────────────
# Tests positivos — carga exitosa
# ──────────────────────────────────────────────────────────────────────────────

def test_carga_exitosa_con_variables_completas():
    """Settings se carga cuando las 3 variables obligatorias están presentes."""
    s = make_settings(**VARS_MINIMAS)
    assert s.MONGODB_DB == "test_db"


def test_cors_origins_default_incluye_puerto_5173():
    """CORS_ORIGINS por defecto incluye http://localhost:5173 (App Usuario)."""
    s = make_settings(**VARS_MINIMAS)
    assert "http://localhost:5173" in s.CORS_ORIGINS


def test_cors_origins_default_incluye_puerto_5174():
    """CORS_ORIGINS por defecto incluye http://localhost:5174 (Backoffice)."""
    s = make_settings(**VARS_MINIMAS)
    assert "http://localhost:5174" in s.CORS_ORIGINS


def test_cors_origins_es_lista():
    """CORS_ORIGINS se parsea como lista cuando viene como string con comas."""
    s = make_settings(
        **VARS_MINIMAS,
        CORS_ORIGINS="http://ejemplo.com,http://otro.com",
    )
    assert isinstance(s.CORS_ORIGINS, list)
    assert len(s.CORS_ORIGINS) == 2
    assert "http://ejemplo.com" in s.CORS_ORIGINS


def test_valores_por_defecto_de_ollama():
    """OLLAMA_URL y OLLAMA_MODEL tienen defaults correctos."""
    s = make_settings(**VARS_MINIMAS)
    assert s.OLLAMA_URL == "http://localhost:11434/api/chat"
    assert s.OLLAMA_MODEL == "llama3.2"


def test_port_por_defecto_es_8000():
    """PORT por defecto es 8000."""
    s = make_settings(**VARS_MINIMAS)
    assert s.PORT == 8000


# ──────────────────────────────────────────────────────────────────────────────
# Tests de validación — falla rápido con mensaje claro
# ──────────────────────────────────────────────────────────────────────────────

def test_error_claro_si_falta_mongodb_url():
    """
    Si MONGODB_URL no está definida, Settings debe lanzar ValidationError
    y el error debe indicar exactamente el campo 'MONGODB_URL'.
    """
    vars_incompletas = {k: v for k, v in VARS_MINIMAS.items() if k != "MONGODB_URL"}
    with pytest.raises(ValidationError) as exc_info:
        make_settings(**vars_incompletas)
    campos_con_error = [str(e["loc"][0]) for e in exc_info.value.errors()]
    assert "MONGODB_URL" in campos_con_error, (
        f"Se esperaba error en 'MONGODB_URL', se obtuvieron: {campos_con_error}"
    )


def test_error_claro_si_falta_mongodb_db():
    """
    Si MONGODB_DB no está definida, Settings debe lanzar ValidationError
    y el error debe indicar exactamente el campo 'MONGODB_DB'.
    """
    vars_incompletas = {k: v for k, v in VARS_MINIMAS.items() if k != "MONGODB_DB"}
    with pytest.raises(ValidationError) as exc_info:
        make_settings(**vars_incompletas)
    campos_con_error = [str(e["loc"][0]) for e in exc_info.value.errors()]
    assert "MONGODB_DB" in campos_con_error, (
        f"Se esperaba error en 'MONGODB_DB', se obtuvieron: {campos_con_error}"
    )


# ──────────────────────────────────────────────────────────────────────────────
# Tests de seguridad — ningún secreto en texto plano
# ──────────────────────────────────────────────────────────────────────────────

def test_admin_key_es_secret_str():
    """ADMIN_KEY debe ser SecretStr: su valor real no aparece en str() ni repr()."""
    from pydantic import SecretStr
    s = make_settings(**VARS_MINIMAS)
    assert isinstance(s.ADMIN_KEY, SecretStr), (
        "ADMIN_KEY debe ser de tipo SecretStr, no str"
    )
    valor_real = "clave_de_prueba_segura"
    assert valor_real not in str(s.ADMIN_KEY), "ADMIN_KEY expone valor en str()"
    assert valor_real not in repr(s.ADMIN_KEY), "ADMIN_KEY expone valor en repr()"


def test_mongodb_url_no_expone_password_en_repr_de_settings():
    """
    Si MONGODB_URL contiene una contraseña, esta no debe aparecer
    en la representación textual del objeto Settings completo.
    """
    s = make_settings(
        MONGODB_URL="mongodb://usuario:SUPERSECRETA_123@localhost:27017",
        MONGODB_DB="test_db",
        ADMIN_KEY="clave",
    )
    representacion_completa = repr(s) + str(s)
    assert "SUPERSECRETA_123" not in representacion_completa, (
        "La contraseña de MONGODB_URL está expuesta en la representación de Settings"
    )


def test_admin_key_no_expone_valor_en_repr_de_settings():
    """El valor de ADMIN_KEY no debe aparecer en repr(settings)."""
    s = make_settings(**VARS_MINIMAS)
    assert "clave_de_prueba_segura" not in repr(s), (
        "ADMIN_KEY está expuesta en repr(settings)"
    )
