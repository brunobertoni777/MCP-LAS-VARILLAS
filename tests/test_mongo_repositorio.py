"""
tests/test_mongo_repositorio.py
───────────────────────────────
T2 (Parte 03) — Pruebas de MongoBookRepository con dobles de colección.

No abren conexiones ni usan MongoDB real: verifican la traducción entre
documentos Mongo (con `_id` tipo ObjectId) y los modelos Pydantic.
"""
from datetime import datetime, timezone

import pytest
from bson import ObjectId
from pymongo import ASCENDING, DESCENDING

from models.libro import LibroDB, LibroOut
from models.fragmento import TagueoInfo
from repositories.mongo import MongoBookRepository


# ── Dobles de colección y cursor ──────────────────────────────────────────────

class CursorFalso:
    """Cursor asíncrono mínimo compatible con el uso del repositorio."""

    def __init__(self, documentos):
        self.documentos = list(documentos)
        self.ordenes = []
        self._iterador = None

    def sort(self, especificacion):
        self.ordenes.append(especificacion)
        # Reproduce el orden de Mongo: se aplica de derecha a izquierda.
        for campo, direccion in reversed(especificacion):
            self.documentos.sort(
                key=lambda documento: documento.get(campo),
                reverse=(direccion == DESCENDING),
            )
        return self

    def __aiter__(self):
        self._iterador = iter(self.documentos)
        return self

    async def __anext__(self):
        try:
            return next(self._iterador)
        except StopIteration:
            raise StopAsyncIteration


class ResultadoUpdateFalso:
    """Resultado mínimo de `update_one`."""

    def __init__(self, matched_count, modified_count):
        self.matched_count = matched_count
        self.modified_count = modified_count


class ColeccionFalsa:
    """Colección asíncrona mínima para `find`, `find_one` y `update_one`."""

    def __init__(self, documentos=None):
        self.documentos = list(documentos or [])
        self.consultas = []
        self.actualizaciones = []
        self.cursor = None

    def find(self, consulta):
        self.consultas.append(consulta)
        resultados = [
            documento
            for documento in self.documentos
            if all(documento.get(campo) == valor for campo, valor in consulta.items())
        ]
        self.cursor = CursorFalso(resultados)
        return self.cursor

    async def find_one(self, consulta):
        self.consultas.append(consulta)
        for documento in self.documentos:
            if all(documento.get(campo) == valor for campo, valor in consulta.items()):
                return dict(documento)
        return None

    async def update_one(self, filtro, actualizacion):
        self.actualizaciones.append((filtro, actualizacion))
        for documento in self.documentos:
            if all(documento.get(campo) == valor for campo, valor in filtro.items()):
                cambios = actualizacion.get("$set", {})
                modificado = any(
                    documento.get(campo) != valor
                    for campo, valor in cambios.items()
                )
                if modificado:
                    documento.update(cambios)
                return ResultadoUpdateFalso(
                    matched_count=1,
                    modified_count=1 if modificado else 0,
                )
        return ResultadoUpdateFalso(matched_count=0, modified_count=0)


class DBFalsa:
    """Base de datos mínima que devuelve colecciones falsas por nombre."""

    def __init__(self, libros=None, fragmentos=None):
        self.colecciones = {
            "libros": ColeccionFalsa(libros),
            "fragmentos": ColeccionFalsa(fragmentos),
            "meta": ColeccionFalsa(),
            "cargas": ColeccionFalsa(),
        }

    def __getitem__(self, nombre):
        return self.colecciones[nombre]


def _documento_libro(slug, estado="borrador", creado=None, hash_texto=None):
    """Documento crudo tal como lo devolvería MongoDB."""
    return {
        "_id": ObjectId(),
        "slug": slug,
        "titulo": slug.replace("-", " ").title(),
        "autor": "Autor de Prueba",
        "anio": 2024,
        "fuente_tipo": "primaria",
        "estado": estado,
        "resumen": "",
        "temas": [],
        "hash_texto": hash_texto,
        "creado": creado or datetime(2024, 1, 1, tzinfo=timezone.utc),
    }


def _documento_fragmento(
    id="frag_01",
    libro_slug="libro-mongo",
    orden=1,
    contenido="Texto original",
    titulo="Título",
    tags=None,
    metadata=None,
    tagueo=None,
):
    """Documento crudo de fragmento tal como lo devolvería MongoDB."""
    return {
        "id": id,
        "libro_id": "id-libro",
        "libro_slug": libro_slug,
        "orden": orden,
        "seccion": "",
        "titulo": titulo,
        "contenido": contenido,
        "tags": list(tags or []),
        "metadata": dict(metadata or {}),
        "tagueo": dict(tagueo or {"origen": "automatico", "revisado": False}),
    }


# ── listar_libros() ───────────────────────────────────────────────────────────

async def test_listar_libros_normaliza_objectid_a_str():
    """`listar_libros()` convierte `_id` ObjectId y valida LibroDB."""
    documento = _documento_libro("libro-mongo")
    repo = MongoBookRepository(DBFalsa([documento]))

    libros = await repo.listar_libros()

    assert len(libros) == 1
    assert isinstance(libros[0], LibroDB)
    assert libros[0].id == str(documento["_id"])


async def test_listar_libros_sin_filtro_consulta_vacia():
    """Sin estado, la consulta a Mongo es vacía."""
    db = DBFalsa([_documento_libro("libro-mongo")])
    repo = MongoBookRepository(db)

    await repo.listar_libros()

    assert db["libros"].consultas[-1] == {}


async def test_listar_libros_filtra_por_estado_en_mongo():
    """Con estado, la consulta filtra por ese campo."""
    db = DBFalsa([
        _documento_libro("libro-borrador", estado="borrador"),
        _documento_libro("libro-publicado", estado="publicado"),
    ])
    repo = MongoBookRepository(db)

    libros = await repo.listar_libros("publicado")

    assert db["libros"].consultas[-1] == {"estado": "publicado"}
    assert [libro.slug for libro in libros] == ["libro-publicado"]


async def test_listar_libros_ordena_por_creado_desc_y_slug_asc():
    """El cursor recibe el orden creado descendente y slug ascendente."""
    db = DBFalsa([
        _documento_libro(
            "libro-viejo",
            creado=datetime(2024, 1, 1, tzinfo=timezone.utc),
        ),
        _documento_libro(
            "libro-nuevo",
            creado=datetime(2024, 6, 1, tzinfo=timezone.utc),
        ),
    ])
    repo = MongoBookRepository(db)

    libros = await repo.listar_libros()

    assert db["libros"].cursor.ordenes == [
        [("creado", DESCENDING), ("slug", ASCENDING)]
    ]
    assert [libro.slug for libro in libros] == ["libro-nuevo", "libro-viejo"]


# ── Lecturas puntuales ────────────────────────────────────────────────────────

async def test_obtener_libro_normaliza_objectid():
    """`obtener_libro()` también convierte `_id` a str."""
    documento = _documento_libro("libro-uno")
    repo = MongoBookRepository(DBFalsa([documento]))

    libro = await repo.obtener_libro("libro-uno")

    assert libro is not None
    assert libro.id == str(documento["_id"])


async def test_buscar_libro_por_hash_normaliza_objectid():
    """`buscar_libro_por_hash()` también convierte `_id` a str."""
    documento = _documento_libro("libro-hash", hash_texto="abc123")
    repo = MongoBookRepository(DBFalsa([documento]))

    libro = await repo.buscar_libro_por_hash("abc123")

    assert libro is not None
    assert libro.id == str(documento["_id"])


# ── listar_libros_publicados() ────────────────────────────────────────────────

async def test_listar_libros_publicados_devuelve_libro_out():
    """`listar_libros_publicados()` devuelve LibroOut con `id` normalizado."""
    documento = _documento_libro("libro-publicado", estado="publicado")
    repo = MongoBookRepository(DBFalsa([documento]))

    publicados = await repo.listar_libros_publicados()

    assert len(publicados) == 1
    assert isinstance(publicados[0], LibroOut)
    assert publicados[0].id == str(documento["_id"])


async def test_listar_libros_publicados_delega_en_listar_libros(monkeypatch):
    """`listar_libros_publicados()` reutiliza `listar_libros('publicado')`."""
    repo = MongoBookRepository(DBFalsa())
    llamadas = []

    async def listar_libros_falso(estado=None):
        llamadas.append(estado)
        return []

    monkeypatch.setattr(repo, "listar_libros", listar_libros_falso)

    assert await repo.listar_libros_publicados() == []
    assert llamadas == ["publicado"]


# ── actualizar_fragmento() ────────────────────────────────────────────────────

async def test_actualizar_fragmento_inexistente_devuelve_false():
    """Sin documento que coincida, `matched_count=0` se traduce en False."""
    repo = MongoBookRepository(DBFalsa(fragmentos=[]))

    assert await repo.actualizar_fragmento("no-existe", {"contenido": "Nuevo"}) is False


async def test_actualizar_fragmento_con_cambio_real_devuelve_true():
    """Un cambio real devuelve True y persiste el `$set`."""
    documento = _documento_fragmento()
    db = DBFalsa(fragmentos=[documento])
    repo = MongoBookRepository(db)

    assert await repo.actualizar_fragmento(
        "frag_01", {"contenido": "Texto nuevo"}
    ) is True
    assert documento["contenido"] == "Texto nuevo"


async def test_actualizar_fragmento_no_op_devuelve_false():
    """`modified_count=0` se traduce en False."""
    documento = _documento_fragmento(contenido="Texto original")
    db = DBFalsa(fragmentos=[documento])
    repo = MongoBookRepository(db)

    assert await repo.actualizar_fragmento(
        "frag_01", {"contenido": "Texto original"}
    ) is False


async def test_actualizar_fragmento_campos_vacios_no_llama_update_one():
    """Sin campos no se toca la colección."""
    db = DBFalsa(fragmentos=[_documento_fragmento()])
    repo = MongoBookRepository(db)

    assert await repo.actualizar_fragmento("frag_01", {}) is False
    assert db["fragmentos"].actualizaciones == []


async def test_actualizar_fragmento_normaliza_tags_antes_del_set():
    """Los tags se normalizan antes de construir el `$set`."""
    documento = _documento_fragmento(tags=["viejo"])
    db = DBFalsa(fragmentos=[documento])
    repo = MongoBookRepository(db)

    assert await repo.actualizar_fragmento(
        "frag_01", {"tags": ["Ferrocarril", "estación"]}
    ) is True

    filtro, actualizacion = db["fragmentos"].actualizaciones[-1]
    assert filtro == {"id": "frag_01"}
    assert actualizacion["$set"]["tags"] == ["ferrocarril", "estacion"]
    assert documento["tags"] == ["ferrocarril", "estacion"]


async def test_actualizar_fragmento_convierte_tagueo_a_dict():
    """Un TagueoInfo se convierte a dict antes de persistirse."""
    documento = _documento_fragmento()
    db = DBFalsa(fragmentos=[documento])
    repo = MongoBookRepository(db)

    assert await repo.actualizar_fragmento(
        "frag_01", {"tagueo": TagueoInfo(origen="manual", revisado=True)}
    ) is True

    assert documento["tagueo"] == {"origen": "manual", "revisado": True}
