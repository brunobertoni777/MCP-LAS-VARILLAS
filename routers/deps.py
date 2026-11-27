"""
routers/deps.py
───────────────
Dependencias compartidas por los routers de la API.
"""
from db import get_db_async
from repositories.base import BookRepository
from repositories.mongo import MongoBookRepository


def get_repo() -> BookRepository:
    """Inyección de dependencias para el repositorio (sobreescribible en tests)."""
    return MongoBookRepository(get_db_async())
