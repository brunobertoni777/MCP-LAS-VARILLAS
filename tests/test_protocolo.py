"""
tests/test_protocolo.py
───────────────────────
Verifica que tanto FakeBookRepository como MongoBookRepository
cumplen estrictamente con el protocolo BookRepository en tiempo de ejecución.
"""
from repositories.base import BookRepository
from repositories.fake import FakeBookRepository
from repositories.mongo import MongoBookRepository


def test_fake_repo_satisface_protocolo():
    """FakeBookRepository debe ser una instancia válida de BookRepository."""
    fake = FakeBookRepository()
    assert isinstance(fake, BookRepository)


def test_mongo_repo_satisface_protocolo():
    """MongoBookRepository debe ser una instancia válida de BookRepository."""
    # Instanciamos con un objeto dummy ya que isinstance con runtime_checkable
    # inspecciona métodos y firmas sin necesidad de llamar a la base de datos
    class DummyDB(dict):
        def __getitem__(self, item):
            return self

    mongo_repo = MongoBookRepository(DummyDB())
    assert isinstance(mongo_repo, BookRepository)
