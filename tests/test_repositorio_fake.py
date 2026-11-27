"""
tests/test_repositorio_fake.py
──────────────────────────────
T5 — Batería de pruebas para FakeBookRepository (implementación en memoria
del protocolo BookRepository).
11 tests unitarios asíncronos sin base de datos ni red.
"""
import pytest
from datetime import datetime, timezone
from models.libro import LibroIn, LibroDB, LibroOut
from models.fragmento import FragmentoDB, FragmentoOut, TagueoInfo
from tests.ayudas import crear_fragmento_db, crear_libro_db, sembrar_libro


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


# ═══════════════════════════════════════════════════════════════════════════════
# T2 (Parte 03) — listar_libros() y listar_libros_publicados()
# ═══════════════════════════════════════════════════════════════════════════════

async def test_listar_libros_devuelve_todos(repo):
    """listar_libros() sin filtro devuelve borradores y publicados."""
    sembrar_libro(repo, crear_libro_db(slug="libro-b", estado="borrador"))
    sembrar_libro(repo, crear_libro_db(slug="libro-a", estado="publicado"))

    libros = await repo.listar_libros()

    assert {libro.slug for libro in libros} == {"libro-a", "libro-b"}
    assert all(isinstance(libro, LibroDB) for libro in libros)


async def test_listar_libros_filtra_por_estado(repo):
    """listar_libros(estado) devuelve solo los libros de ese estado."""
    sembrar_libro(repo, crear_libro_db(slug="libro-borrador", estado="borrador"))
    sembrar_libro(repo, crear_libro_db(slug="libro-publicado", estado="publicado"))

    publicados = await repo.listar_libros("publicado")
    borradores = await repo.listar_libros("borrador")

    assert [libro.slug for libro in publicados] == ["libro-publicado"]
    assert [libro.slug for libro in borradores] == ["libro-borrador"]
    assert await repo.listar_libros("inexistente") == []


async def test_listar_libros_ordena_creado_desc_y_slug_asc(repo):
    """Ordena por creado descendente; los empates se resuelven por slug ascendente."""
    sembrar_libro(
        repo,
        crear_libro_db(slug="libro-viejo", creado=datetime(2024, 1, 1, tzinfo=timezone.utc)),
    )
    sembrar_libro(
        repo,
        crear_libro_db(slug="libro-nuevo", creado=datetime(2024, 6, 1, tzinfo=timezone.utc)),
    )
    sembrar_libro(
        repo,
        crear_libro_db(slug="libro-b", creado=datetime(2024, 3, 1, tzinfo=timezone.utc)),
    )
    sembrar_libro(
        repo,
        crear_libro_db(slug="libro-a", creado=datetime(2024, 3, 1, tzinfo=timezone.utc)),
    )

    libros = await repo.listar_libros()

    assert [libro.slug for libro in libros] == [
        "libro-nuevo",
        "libro-a",
        "libro-b",
        "libro-viejo",
    ]


async def test_listar_libros_normaliza_creado_naive_para_ordenar(repo):
    """Un creado naive no rompe el orden frente a uno con zona horaria."""
    sembrar_libro(repo, crear_libro_db(slug="libro-naive", creado=datetime(2024, 5, 1)))
    sembrar_libro(
        repo,
        crear_libro_db(slug="libro-aware", creado=datetime(2024, 1, 1, tzinfo=timezone.utc)),
    )

    libros = await repo.listar_libros()

    assert [libro.slug for libro in libros] == ["libro-naive", "libro-aware"]


async def test_listar_libros_publicados_devuelve_libro_out_con_id(repo):
    """listar_libros_publicados() mantiene el contrato de LibroOut con `id`."""
    sembrar_libro(
        repo,
        crear_libro_db(
            slug="libro-publicado",
            estado="publicado",
            libro_id="id-publicado",
        ),
    )

    publicados = await repo.listar_libros_publicados()

    assert len(publicados) == 1
    assert isinstance(publicados[0], LibroOut)
    assert publicados[0].id == "id-publicado"


async def test_listar_libros_publicados_delega_en_listar_libros(repo, monkeypatch):
    """listar_libros_publicados() reutiliza listar_libros('publicado')."""
    llamadas = []

    async def listar_libros_falso(estado=None):
        llamadas.append(estado)
        return []

    monkeypatch.setattr(repo, "listar_libros", listar_libros_falso)

    assert await repo.listar_libros_publicados() == []
    assert llamadas == ["publicado"]


# ═══════════════════════════════════════════════════════════════════════════════
# T3 (Parte 03) — actualizar_fragmento()
# ═══════════════════════════════════════════════════════════════════════════════

async def test_actualizar_fragmento_inexistente_devuelve_false(repo):
    """Un fragmento inexistente no se puede actualizar."""
    assert await repo.actualizar_fragmento("no-existe", {"contenido": "Nuevo"}) is False


async def test_actualizar_fragmento_contenido(repo):
    """Cambiar el contenido devuelve True y persiste el cambio."""
    fragmento = crear_fragmento_db(id="frag_t3_01", contenido="Texto original")
    sembrar_libro(repo, crear_libro_db(slug="libro-prueba"), (fragmento,))

    assert await repo.actualizar_fragmento(
        "frag_t3_01", {"contenido": "Texto nuevo"}
    ) is True

    actualizado = await repo.obtener_fragmento("frag_t3_01")
    assert actualizado.contenido == "Texto nuevo"


async def test_actualizar_fragmento_tags_normalizados(repo):
    """Los tags se normalizan antes de persistir."""
    fragmento = crear_fragmento_db(id="frag_t3_tags", tags=["viejo"])
    sembrar_libro(repo, crear_libro_db(slug="libro-prueba"), (fragmento,))

    assert await repo.actualizar_fragmento(
        "frag_t3_tags", {"tags": ["Ferrocarril", "estación"]}
    ) is True

    actualizado = await repo.obtener_fragmento("frag_t3_tags")
    assert actualizado.tags == ["ferrocarril", "estacion"]


async def test_actualizar_fragmento_tagueo_completo(repo):
    """Un tagueo completo enviado como dict se persiste."""
    fragmento = crear_fragmento_db(id="frag_t3_tagueo")
    sembrar_libro(repo, crear_libro_db(slug="libro-prueba"), (fragmento,))

    assert await repo.actualizar_fragmento(
        "frag_t3_tagueo",
        {"tagueo": {"origen": "manual", "revisado": True}},
    ) is True

    actualizado = await repo.obtener_fragmento("frag_t3_tagueo")
    assert actualizado.tagueo.origen == "manual"
    assert actualizado.tagueo.revisado is True


async def test_actualizar_fragmento_sin_cambios_devuelve_false(repo):
    """Actualizar con el mismo valor no cuenta como cambio."""
    fragmento = crear_fragmento_db(id="frag_t3_noop", contenido="Texto original")
    sembrar_libro(repo, crear_libro_db(slug="libro-prueba"), (fragmento,))

    assert await repo.actualizar_fragmento(
        "frag_t3_noop", {"contenido": "Texto original"}
    ) is False


async def test_actualizar_fragmento_tags_equivalentes_devuelve_false(repo):
    """Tags que normalizan al mismo valor no cuentan como cambio."""
    fragmento = crear_fragmento_db(id="frag_t3_tags_noop", tags=["ferrocarril"])
    sembrar_libro(repo, crear_libro_db(slug="libro-prueba"), (fragmento,))

    assert await repo.actualizar_fragmento(
        "frag_t3_tags_noop", {"tags": ["Ferrocarril", " ferrocarril "]}
    ) is False


async def test_actualizar_fragmento_metadata_vacia_limpia(repo):
    """`metadata={}` limpia la metadata existente."""
    fragmento = crear_fragmento_db(id="frag_t3_meta", metadata={"clave": "valor"})
    sembrar_libro(repo, crear_libro_db(slug="libro-prueba"), (fragmento,))

    assert await repo.actualizar_fragmento("frag_t3_meta", {"metadata": {}}) is True

    actualizado = await repo.obtener_fragmento("frag_t3_meta")
    assert actualizado.metadata == {}


async def test_actualizar_fragmento_titulo_vacio_limpia(repo):
    """`titulo=""` limpia el título existente."""
    fragmento = crear_fragmento_db(id="frag_t3_titulo", titulo="Capítulo")
    sembrar_libro(repo, crear_libro_db(slug="libro-prueba"), (fragmento,))

    assert await repo.actualizar_fragmento("frag_t3_titulo", {"titulo": ""}) is True

    actualizado = await repo.obtener_fragmento("frag_t3_titulo")
    assert actualizado.titulo == ""
