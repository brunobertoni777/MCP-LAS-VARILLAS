"""
tests/test_repositorio_fake.py
──────────────────────────────
T5 — Batería de pruebas para FakeBookRepository (implementación en memoria
del protocolo BookRepository).
11 tests unitarios asíncronos sin base de datos ni red.
"""
import pytest
from models.libro import LibroIn, LibroDB, LibroOut
from models.fragmento import FragmentoDB, FragmentoOut, TagueoInfo


@pytest.fixture
def repo():
    from repositories.fake import FakeBookRepository
    return FakeBookRepository()


async def test_crear_y_listar_libro(repo):
    """crear libro borrador -> no aparece en listar_libros_publicados."""
    libro_in = LibroIn(
        slug="mi-libro",
        titulo="Mi Libro",
        autor="Autor de Prueba",
        anio=2024,
        fuente_tipo="primaria",
        resumen="Un resumen",
        temas=["historia"],
    )
    libro_id = await repo.crear_libro(libro_in)
    assert libro_id is not None
    assert isinstance(libro_id, str)

    publicados = await repo.listar_libros_publicados()
    assert len(publicados) == 0


async def test_publicar_libro(repo):
    """actualizar estado a 'publicado' -> aparece en listar_libros_publicados."""
    libro_in = LibroIn(
        slug="libro-pub",
        titulo="Libro a Publicar",
        autor="Autor",
        anio=2020,
        fuente_tipo="secundaria",
    )
    await repo.crear_libro(libro_in)

    # Actualizamos el estado
    modificado = await repo.actualizar_libro("libro-pub", {"estado": "publicado"})
    assert modificado is True

    publicados = await repo.listar_libros_publicados()
    assert len(publicados) == 1
    assert publicados[0].slug == "libro-pub"
    assert isinstance(publicados[0], LibroOut)


async def test_obtener_libro_inexistente(repo):
    """obtener_libro con slug que no existe devuelve None."""
    libro = await repo.obtener_libro("no-existe")
    assert libro is None


async def test_eliminar_libro_elimina_fragmentos(repo):
    """eliminar_libro borra el libro y todos sus fragmentos asociados."""
    libro_in = LibroIn(
        slug="libro-borrar",
        titulo="Para Borrar",
        autor="Autor",
        anio=2021,
        fuente_tipo="primaria",
    )
    await repo.crear_libro(libro_in)

    frag = FragmentoDB(
        id="libro-borrar_01",
        libro_id="id-fake",
        libro_slug="libro-borrar",
        orden=1,
        contenido="Texto del fragmento",
    )
    await repo.guardar_fragmentos([frag])

    # Verificamos que existen
    assert await repo.obtener_libro("libro-borrar") is not None
    assert len(await repo.listar_fragmentos("libro-borrar")) == 1

    # Eliminamos
    eliminado = await repo.eliminar_libro("libro-borrar")
    assert eliminado is True
    assert await repo.obtener_libro("libro-borrar") is None
    assert len(await repo.listar_fragmentos("libro-borrar")) == 0


async def test_guardar_fragmentos_normaliza_tags(repo):
    """guardar_fragmentos normaliza los tags antes de persistir."""
    frag = FragmentoDB(
        id="frag_tags_01",
        libro_id="id-fake",
        libro_slug="slug-tags",
        orden=1,
        contenido="Texto con tags",
        tags=["Ferrocarril", "  ferrocarril ", "Estación"],
    )
    await repo.guardar_fragmentos([frag])

    recuperado = await repo.obtener_fragmento("frag_tags_01")
    assert recuperado is not None
    assert recuperado.tags == ["ferrocarril", "estacion"]


async def test_buscar_por_tags_filtra_por_libro(repo):
    """buscar_por_tags con libro_slug filtra solo fragmentos de ese libro."""
    frag1 = FragmentoDB(
        id="f1",
        libro_id="id1",
        libro_slug="libro-1",
        orden=1,
        contenido="Contenido 1",
        tags=["ferrocarril"],
    )
    frag2 = FragmentoDB(
        id="f2",
        libro_id="id2",
        libro_slug="libro-2",
        orden=1,
        contenido="Contenido 2",
        tags=["ferrocarril"],
    )
    await repo.guardar_fragmentos([frag1, frag2])

    res = await repo.buscar_por_tags(["ferrocarril"], libro_slug="libro-1")
    assert len(res) == 1
    assert res[0].id == "f1"
    assert res[0].libro_slug == "libro-1"


async def test_buscar_por_tags_sin_filtro(repo):
    """buscar_por_tags sin libro_slug devuelve de todos los libros."""
    frag1 = FragmentoDB(
        id="f1_all",
        libro_id="id1",
        libro_slug="libro-1",
        orden=1,
        contenido="Contenido 1",
        tags=["tren"],
    )
    frag2 = FragmentoDB(
        id="f2_all",
        libro_id="id2",
        libro_slug="libro-2",
        orden=1,
        contenido="Contenido 2",
        tags=["tren"],
    )
    await repo.guardar_fragmentos([frag1, frag2])

    res = await repo.buscar_por_tags(["tren"], libro_slug=None)
    assert len(res) == 2
    ids = {r.id for r in res}
    assert ids == {"f1_all", "f2_all"}


async def test_obtener_fragmento_por_id(repo):
    """obtener_fragmento busca por el campo 'id' (formato {slug}_{orden:02d})."""
    frag = FragmentoDB(
        id="fundacion_01",
        libro_id="libro-xyz",
        libro_slug="fundacion",
        orden=1,
        contenido="Primer fragmento",
    )
    await repo.guardar_fragmentos([frag])

    f = await repo.obtener_fragmento("fundacion_01")
    assert f is not None
    assert f.id == "fundacion_01"
    assert f.contenido == "Primer fragmento"

    inexistente = await repo.obtener_fragmento("no_existe_99")
    assert inexistente is None


async def test_version_inicial(repo):
    """obtener_version() inicial devuelve 0."""
    v = await repo.obtener_version()
    assert v == 0


async def test_incrementar_version(repo):
    """incrementar_version() incrementa de 1 en 1 atómicamente."""
    v1 = await repo.incrementar_version()
    assert v1 == 1
    v2 = await repo.incrementar_version()
    assert v2 == 2
    v3 = await repo.incrementar_version()
    assert v3 == 3
    assert await repo.obtener_version() == 3


async def test_guardar_fragmentos_upsert(repo):
    """guardar dos veces el mismo fragmento no lo duplica, lo actualiza."""
    frag = FragmentoDB(
        id="frag_upsert_01",
        libro_id="id-fake",
        libro_slug="slug-upsert",
        orden=1,
        contenido="Versión inicial",
        tags=["v1"],
    )
    await repo.guardar_fragmentos([frag])
    assert len(await repo.listar_fragmentos("slug-upsert")) == 1

    frag_modificado = FragmentoDB(
        id="frag_upsert_01",
        libro_id="id-fake",
        libro_slug="slug-upsert",
        orden=1,
        contenido="Versión actualizada",
        tags=["v2"],
    )
    await repo.guardar_fragmentos([frag_modificado])

    fragmentos = await repo.listar_fragmentos("slug-upsert")
    assert len(fragmentos) == 1
    assert fragmentos[0].contenido == "Versión actualizada"
