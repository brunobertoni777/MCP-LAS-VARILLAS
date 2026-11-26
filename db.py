"""
db.py
─────
Gestión de conexiones a MongoDB mediante PyMongo.
Expone singletons para clientes síncronos y asíncronos:
- get_db_async(): AsyncDatabase para FastAPI y la API web.
- get_db_sync(): Database síncrona para subprocesos como server.py (MCP) y scripts.
"""
from typing import Any
from pymongo import MongoClient, AsyncMongoClient
from config import settings

_sync_client: MongoClient | None = None
_async_client: AsyncMongoClient | None = None


def get_db_sync() -> Any:
    """Devuelve la base de datos síncrona (MongoClient singleton)."""
    global _sync_client
    if _sync_client is None:
        _sync_client = MongoClient(settings.MONGODB_URL.get_secret_value())
    return _sync_client[settings.MONGODB_DB]


def get_db_async() -> Any:
    """Devuelve la base de datos asíncrona (AsyncMongoClient singleton)."""
    global _async_client
    if _async_client is None:
        _async_client = AsyncMongoClient(settings.MONGODB_URL.get_secret_value())
    return _async_client[settings.MONGODB_DB]


def cerrar_conexiones() -> None:
    """Cierra los clientes singleton si están abiertos (útil para teardown y tests)."""
    global _sync_client, _async_client
    if _sync_client is not None:
        _sync_client.close()
        _sync_client = None
    if _async_client is not None:
        _async_client.close()
        _async_client = None
