"""
auth.py
───────
Módulo de autenticación y seguridad para las rutas de administración (/api/admin/*).
Valida el encabezado 'X-Admin-Key' contra la clave secreta ADMIN_KEY.
Cubre el Criterio B8 del Taller 3.
"""
import secrets
from fastapi import Header, HTTPException, status
from config import settings


def validar_admin_key(
    x_admin_key: str | None = Header(default=None, alias="X-Admin-Key")
) -> str:
    """
    Dependencia FastAPI que valida la presencia y exactitud de la clave de administración.
    Utiliza secrets.compare_digest para prevenir ataques de temporización (timing attacks).
    Lanza HTTP 401 si falta o es inválida.
    """
    if not x_admin_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Clave de administración inválida o ausente.",
        )

    admin_key_esperada = settings.ADMIN_KEY.get_secret_value()

    if not secrets.compare_digest(x_admin_key, admin_key_esperada):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Clave de administración inválida o ausente.",
        )

    return x_admin_key
