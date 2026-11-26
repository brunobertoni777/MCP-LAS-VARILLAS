"""
tests/test_db.py
────────────────
T6 — Verificación de db.py (singletons de conexión sincrónica y asincrónica con PyMongo).
"""
import pytest
from config import settings


def test_get_db_sync():
    """get_db_sync devuelve una Database síncrona con el nombre configurado."""
    from db import get_db_sync
    import pymongo

    db = get_db_sync()
    assert db is not None
    assert db.name == settings.MONGODB_DB
    # Singleton: segunda llamada devuelve el mismo objeto o cliente
    db2 = get_db_sync()
    assert db.client is db2.client


def test_get_db_async():
    """get_db_async devuelve una AsyncDatabase con el nombre configurado."""
    from db import get_db_async
    from pymongo import AsyncMongoClient

    db = get_db_async()
    assert db is not None
    assert db.name == settings.MONGODB_DB
    # Singleton: segunda llamada comparte cliente
    db2 = get_db_async()
    assert db.client is db2.client
