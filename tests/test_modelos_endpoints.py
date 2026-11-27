"""
tests/test_modelos_endpoints.py
───────────────────────────────
T1 (Parte 03) — Contratos Pydantic para los endpoints restantes.

Cubre:
  §1  TagueoPatch        — merge parcial de tagueo
  §2  FragmentoIn        — validaciones del PATCH de fragmentos
  §3  LibroOut           — serialización de `id` (no `_id`)
  §4  LibroAdminOut      — representación administrativa con `hash_texto`
  §5  Modelos de respuesta de los endpoints

Todos los tests son unitarios y no abren conexiones ni usan MongoDB real.
"""
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError


# ── Helpers locales ────────────────────────────────────────────────────────────

def _libro_out(**overrides):
    from models.libro import LibroOut

    datos = dict(
        _id="libro-123",
        slug="mi-libro",
        titulo="Mi Libro",
        autor="Autor de Prueba",
        anio=2024,
        fuente_tipo="primaria",
        estado="publicado",
        resumen="",
        temas=[],
        creado=datetime(2024, 1, 1, tzinfo=timezone.utc),
    )
    datos.update(overrides)
    return LibroOut(**datos)


def _libro_admin_out(**overrides):
    from models.libro import LibroAdminOut

    datos = dict(
        _id="libro-123",
        slug="mi-libro",
        titulo="Mi Libro",
        autor="Autor de Prueba",
        anio=2024,
        fuente_tipo="primaria",
        estado="publicado",
        resumen="",
        temas=[],
        hash_texto=None,
        creado=datetime(2024, 1, 1, tzinfo=timezone.utc),
    )
    datos.update(overrides)
    return LibroAdminOut(**datos)


def _fragmento_out(**overrides):
    from models.fragmento import FragmentoOut, TagueoInfo

    datos = dict(
        id="mi-libro_01",
        libro_slug="mi-libro",
        orden=1,
        contenido="Texto del fragmento.",
        tags=[],
        metadata={},
        tagueo=TagueoInfo(),
    )
    datos.update(overrides)
    return FragmentoOut(**datos)


# ═══════════════════════════════════════════════════════════════════════════════
# §1 — TagueoPatch
# ═══════════════════════════════════════════════════════════════════════════════

def test_tagueo_patch_vacio_es_invalido():
    """Un PATCH de tagueo sin campos no tiene sentido y debe fallar."""
    from models.fragmento import TagueoPatch

    with pytest.raises(ValidationError):
        TagueoPatch()


def test_tagueo_patch_solo_revisado_es_valido():
    """Se puede cambiar únicamente `revisado` sin tocar `origen`."""
    from models.fragmento import TagueoPatch

    tagueo = TagueoPatch(revisado=True)
    assert tagueo.revisado is True
    assert tagueo.origen is None


def test_tagueo_patch_solo_origen_es_valido():
    """Se puede cambiar únicamente `origen` sin tocar `revisado`."""
    from models.fragmento import TagueoPatch

    tagueo = TagueoPatch(origen="manual")
    assert tagueo.origen == "manual"
    assert tagueo.revisado is None


def test_tagueo_patch_ambos_campos_es_valido():
    """Un PATCH completo de tagueo es válido."""
    from models.fragmento import TagueoPatch

    tagueo = TagueoPatch(origen="manual", revisado=True)
    assert tagueo.origen == "manual"
    assert tagueo.revisado is True


def test_tagueo_patch_origen_vacio_es_invalido():
    """`origen` no puede ser una cadena vacía."""
    from models.fragmento import TagueoPatch

    with pytest.raises(ValidationError):
        TagueoPatch(origen="")


def test_tagueo_patch_origen_none_es_invalido():
    """Enviar `origen=None` sin otro campo deja el objeto vacío."""
    from models.fragmento import TagueoPatch

    with pytest.raises(ValidationError):
        TagueoPatch(origen=None)


def test_tagueo_patch_revisado_none_es_invalido():
    """Enviar `revisado=None` sin otro campo deja el objeto vacío."""
    from models.fragmento import TagueoPatch

    with pytest.raises(ValidationError):
        TagueoPatch(revisado=None)


def test_tagueo_patch_revisado_tipo_invalido():
    """`revisado` debe ser booleano."""
    from models.fragmento import TagueoPatch

    with pytest.raises(ValidationError):
        TagueoPatch(revisado="no-es-booleano")


# ═══════════════════════════════════════════════════════════════════════════════
# §2 — FragmentoIn
# ═══════════════════════════════════════════════════════════════════════════════

def test_fragmento_in_vacio_es_invalido():
    """Un PATCH sin ningún campo editable debe fallar."""
    from models.fragmento import FragmentoIn

    with pytest.raises(ValidationError):
        FragmentoIn()


def test_fragmento_in_contenido_vacio_es_invalido():
    """El contenido de un fragmento nunca puede quedar vacío."""
    from models.fragmento import FragmentoIn

    with pytest.raises(ValidationError):
        FragmentoIn(contenido="")


def test_fragmento_in_contenido_tipo_invalido():
    """`contenido` debe ser texto."""
    from models.fragmento import FragmentoIn

    with pytest.raises(ValidationError):
        FragmentoIn(contenido=123)


def test_fragmento_in_acepta_contenido_valido():
    """Un contenido no vacío es válido."""
    from models.fragmento import FragmentoIn

    cambios = FragmentoIn(contenido="Texto nuevo")
    assert cambios.contenido == "Texto nuevo"


def test_fragmento_in_permite_limpiar_titulo_y_seccion():
    """`titulo` y `seccion` aceptan cadena vacía para limpiarse."""
    from models.fragmento import FragmentoIn

    cambios = FragmentoIn(titulo="", seccion="")
    assert cambios.titulo == ""
    assert cambios.seccion == ""


def test_fragmento_in_permite_tags_vacios():
    """`tags: []` es válido para limpiar todos los tags."""
    from models.fragmento import FragmentoIn

    cambios = FragmentoIn(tags=[])
    assert cambios.tags == []


def test_fragmento_in_permite_metadata_vacia():
    """`metadata: {}` es válido para limpiar la metadata."""
    from models.fragmento import FragmentoIn

    cambios = FragmentoIn(metadata={})
    assert cambios.metadata == {}


def test_fragmento_in_acepta_tagueo_parcial():
    """El tagueo se parsea como TagueoPatch y conserva los campos omitidos en None."""
    from models.fragmento import FragmentoIn, TagueoPatch

    cambios = FragmentoIn(tagueo={"revisado": True})
    assert isinstance(cambios.tagueo, TagueoPatch)
    assert cambios.tagueo.revisado is True
    assert cambios.tagueo.origen is None


def test_fragmento_in_rechaza_tagueo_vacio():
    """`tagueo: {}` no es un cambio válido."""
    from models.fragmento import FragmentoIn

    with pytest.raises(ValidationError):
        FragmentoIn(tagueo={})


def test_fragmento_in_rechaza_tagueo_con_origen_vacio():
    """`tagueo: {"origen": ""}` no es válido."""
    from models.fragmento import FragmentoIn

    with pytest.raises(ValidationError):
        FragmentoIn(tagueo={"origen": ""})


def test_fragmento_in_rechaza_tagueo_con_tipo_invalido():
    """`tagueo.revisado` debe ser booleano."""
    from models.fragmento import FragmentoIn

    with pytest.raises(ValidationError):
        FragmentoIn(tagueo={"revisado": "no-es-booleano"})


def test_fragmento_in_rechaza_tags_tipo_invalido():
    """`tags` debe ser una lista de strings."""
    from models.fragmento import FragmentoIn

    with pytest.raises(ValidationError):
        FragmentoIn(tags="no-es-una-lista")


def test_fragmento_in_rechaza_metadata_tipo_invalido():
    """`metadata` debe ser un diccionario."""
    from models.fragmento import FragmentoIn

    with pytest.raises(ValidationError):
        FragmentoIn(metadata="no-es-un-dict")


# ═══════════════════════════════════════════════════════════════════════════════
# §3 — LibroOut: serialización de id
# ═══════════════════════════════════════════════════════════════════════════════

def test_libro_out_serializa_id_y_no_id_mongo():
    """El alias de validación es `_id`, pero la serialización usa `id`."""
    datos = _libro_out().model_dump(by_alias=True)
    assert datos["id"] == "libro-123"
    assert "_id" not in datos


def test_libro_out_en_respuesta_fastapi_usa_id():
    """FastAPI debe devolver `id`, no `_id`, en el JSON de respuesta."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from models.libro import LibroOut

    app = FastAPI()

    @app.get("/libro", response_model=LibroOut)
    def obtener_libro():
        return _libro_out()

    datos = TestClient(app).get("/libro").json()
    assert datos["id"] == "libro-123"
    assert "_id" not in datos


def test_libro_out_valida_documento_mongo():
    """LibroOut sigue aceptando `_id` para validar documentos Mongo."""
    from models.libro import LibroOut

    libro = LibroOut.model_validate({
        "_id": "mongo-123",
        "slug": "mi-libro",
        "titulo": "Mi Libro",
        "autor": "Autor",
        "anio": 2024,
        "fuente_tipo": "primaria",
        "estado": "publicado",
        "resumen": "",
        "temas": [],
        "creado": datetime(2024, 1, 1, tzinfo=timezone.utc),
        "hash_texto": "ignorado",
    })
    assert libro.id == "mongo-123"


# ═══════════════════════════════════════════════════════════════════════════════
# §4 — LibroAdminOut
# ═══════════════════════════════════════════════════════════════════════════════

def test_libro_admin_out_incluye_hash_texto():
    """La representación administrativa expone el hash del texto."""
    libro = _libro_admin_out(hash_texto="abc123")
    assert libro.hash_texto == "abc123"
    assert libro.id == "libro-123"


def test_libro_admin_out_hash_texto_es_opcional():
    """Un libro sin carga finalizada puede tener hash_texto=None."""
    libro = _libro_admin_out()
    assert libro.hash_texto is None


def test_libro_admin_out_es_un_libro_out():
    """LibroAdminOut extiende LibroOut."""
    from models.libro import LibroOut

    assert isinstance(_libro_admin_out(), LibroOut)


def test_libro_admin_out_serializa_id_y_hash_texto():
    """La respuesta administrativa usa `id` y conserva `hash_texto`."""
    datos = _libro_admin_out(hash_texto="abc123").model_dump(by_alias=True)
    assert datos["id"] == "libro-123"
    assert datos["hash_texto"] == "abc123"
    assert "_id" not in datos


# ═══════════════════════════════════════════════════════════════════════════════
# §5 — Modelos de respuesta
# ═══════════════════════════════════════════════════════════════════════════════

def test_libro_detalle_out_anida_libro_y_fragmentos():
    """El detalle público contiene el libro y sus fragmentos."""
    from models.respuestas import LibroDetalleOut

    detalle = LibroDetalleOut(libro=_libro_out(), fragmentos=[_fragmento_out()])
    assert detalle.libro.slug == "mi-libro"
    assert detalle.fragmentos[0].id == "mi-libro_01"


def test_libro_detalle_out_serializa_id_anidado():
    """El `libro` anidado también serializa `id`, no `_id`."""
    from models.respuestas import LibroDetalleOut

    datos = LibroDetalleOut(
        libro=_libro_out(),
        fragmentos=[_fragmento_out()],
    ).model_dump(by_alias=True)
    assert datos["libro"]["id"] == "libro-123"
    assert "_id" not in datos["libro"]


def test_libro_detalle_out_requiere_fragmentos():
    """`fragmentos` es obligatorio en el detalle."""
    from models.respuestas import LibroDetalleOut

    with pytest.raises(ValidationError):
        LibroDetalleOut(libro=_libro_out())


def test_libro_detalle_admin_out_anida_libro_admin():
    """El detalle administrativo incluye el hash del libro."""
    from models.respuestas import LibroDetalleAdminOut

    detalle = LibroDetalleAdminOut(
        libro=_libro_admin_out(hash_texto="abc123"),
        fragmentos=[_fragmento_out()],
    )
    assert detalle.libro.hash_texto == "abc123"


def test_fragmento_editado_out_incluye_version():
    """La respuesta de PATCH devuelve el fragmento y la versión resultante."""
    from models.respuestas import FragmentoEditadoOut

    respuesta = FragmentoEditadoOut(fragmento=_fragmento_out(), version=7)
    assert respuesta.fragmento.id == "mi-libro_01"
    assert respuesta.version == 7


def test_transicion_libro_out_estado_valido():
    """Las transiciones solo admiten `borrador` o `publicado`."""
    from models.respuestas import TransicionLibroOut

    respuesta = TransicionLibroOut(
        ok=True,
        slug="mi-libro",
        estado="publicado",
        version=8,
    )
    assert respuesta.estado == "publicado"


def test_transicion_libro_out_estado_invalido():
    """Un estado fuera del Literal debe fallar."""
    from models.respuestas import TransicionLibroOut

    with pytest.raises(ValidationError):
        TransicionLibroOut(
            ok=True,
            slug="mi-libro",
            estado="archivado",
            version=8,
        )


def test_eliminar_libro_out_incluye_version():
    """La respuesta de DELETE informa el slug y la versión resultante."""
    from models.respuestas import EliminarLibroOut

    respuesta = EliminarLibroOut(ok=True, slug="mi-libro", version=9)
    assert respuesta.ok is True
    assert respuesta.slug == "mi-libro"
    assert respuesta.version == 9
