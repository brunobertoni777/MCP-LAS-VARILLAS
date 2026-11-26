"""
tests/test_entorno.py
─────────────────────
T1 — Verificación del entorno base.
Estos tests validan que las dependencias nuevas están instaladas
y que la API asíncrona de pymongo (AsyncMongoClient) está disponible.

TDD: deben FALLAR antes de actualizar requirements.txt e instalar.
"""
import sys
from importlib import import_module


def test_pymongo_importable():
    """pymongo debe poder importarse sin errores."""
    pymongo = import_module("pymongo")
    assert pymongo is not None


def test_pymongo_version_minima():
    """La versión instalada de pymongo debe ser >= 4.9."""
    import pymongo
    partes = [int(x) for x in pymongo.version.split(".")[:2]]
    assert partes >= [4, 9], (
        f"Se requiere pymongo>=4.9, se encontró {pymongo.version}"
    )


def test_async_mongo_client_disponible():
    """AsyncMongoClient debe existir en pymongo (disponible desde 4.9)."""
    from pymongo import AsyncMongoClient  # noqa: F401


def test_pytest_asyncio_importable():
    """pytest-asyncio debe estar instalado."""
    import_module("pytest_asyncio")


async def test_asyncio_mode_auto():
    """
    Verifica que asyncio_mode=auto funciona: este test es async def
    y no necesita el decorador @pytest.mark.asyncio para correr.
    """
    import asyncio
    resultado = await asyncio.sleep(0, result="ok")
    assert resultado == "ok"


def test_python_version():
    """El proyecto usa Python 3.13 como baseline."""
    assert sys.version_info >= (3, 13), (
        f"Se requiere Python 3.13+, se encontró {sys.version}"
    )
