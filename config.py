# config.py
# ─────────────────────────────────────────────────────────────────────────────
# Configuración centralizada del proyecto usando pydantic-settings.
#
# Reglas de seguridad (ver CLAUDE.md):
#   - MONGODB_URL y ADMIN_KEY son SecretStr: nunca aparecen en repr/str/logs.
#   - Para usar su valor real: settings.MONGODB_URL.get_secret_value()
#   - Nunca loguear settings.model_dump() completo en producción.
# ─────────────────────────────────────────────────────────────────────────────

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",          # ignora variables del .env que no estén declaradas
    )

    # ── Base de datos (obligatorias, sin default) ──────────────────────────
    MONGODB_URL: SecretStr       # SecretStr: enmascara URI+contraseña en repr
    MONGODB_DB: str

    # ── Autenticación (obligatoria, sin default) ───────────────────────────
    ADMIN_KEY: SecretStr         # SecretStr: enmascara la clave en repr y logs

    # ── CORS ──────────────────────────────────────────────────────────────
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",   # App Usuario (React + Vite)
        "http://localhost:5174",   # Backoffice  (React + Vite)
    ]

    # ── LLM ───────────────────────────────────────────────────────────────
    OLLAMA_URL: str = "http://localhost:11434/api/chat"
    OLLAMA_MODEL: str = "llama3.2"

    # ── Servidor ──────────────────────────────────────────────────────────
    HOST: str = "127.0.0.1"
    PORT: int = 8000
    MAX_PARTE_CHARS: int = 150000  # Tope de seguridad servidor (Criterio B5, 413)

    # ── Agente ────────────────────────────────────────────────────────────
    MAX_ITER: int = 5
    MAX_MSG_CHARS: int = 2000
    MAX_HISTORY: int = 20

    # ── Validadores ───────────────────────────────────────────────────────

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parsear_cors_origins(cls, v: object) -> object:
        """
        Acepta CORS_ORIGINS tanto como lista (uso programático / tests)
        como string separado por comas (variable de entorno).
        Ejemplo de .env: CORS_ORIGINS=http://localhost:5173,http://localhost:5174
        """
        if isinstance(v, str):
            return [origen.strip() for origen in v.split(",") if origen.strip()]
        return v


# Singleton global — se crea una sola vez al importar el módulo.
# Si falta MONGODB_URL, MONGODB_DB o ADMIN_KEY, la aplicación falla aquí
# con un ValidationError claro ANTES de arrancar cualquier servidor.
settings = Settings()

# ── Aliases de compatibilidad para módulos heredados del Taller 2.2 ───────────
# agent.py importa estas constantes directamente desde config.
MAX_ITER: int = settings.MAX_ITER
MAX_HISTORY: int = settings.MAX_HISTORY
TOOL_STATUS: dict = {
    "buscar_fragmentos":    "Buscando fragmentos relevantes...",
    "obtener_libro":        "Obteniendo datos del libro...",
    "listar_libros":        "Listando libros disponibles...",
    "buscar_por_tags":      "Buscando por etiquetas...",
    "obtener_version":      "Consultando versión del corpus...",
}
