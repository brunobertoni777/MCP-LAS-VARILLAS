"""
tests/test_modelos.py
─────────────────────
T3 — Modelos Pydantic (libros, fragmentos) + normalizar_tags().

Secciones:
  §1  normalizar_tags()           — función pura en services/tagger.py
  §2  LibroIn                     — validación de entrada (POST admin)
  §3  LibroDB                     — representación interna completa
  §4  TagueoInfo                  — sub-modelo del fragmento
  §5  FragmentoDB                 — representación interna de fragmento
  §6  FragmentoOut                — representación pública de fragmento

TDD: todos deben FALLAR antes de crear models/ y services/.
"""
import pytest
from datetime import datetime, timezone
from pydantic import ValidationError


# ═══════════════════════════════════════════════════════════════════════════════
# §1 — normalizar_tags()
# ═══════════════════════════════════════════════════════════════════════════════

def test_normalizar_tags_ejemplo_del_contrato():
    """
    Ejemplo exacto del contrato del Taller 3:
    ["Ferrocarril", "  ferrocarril ", "Estación"] → ["ferrocarril", "estacion"]
    Se mantiene el orden de primera aparición y se eliminan duplicados.
    """
    from services.tagger import normalizar_tags
    resultado = normalizar_tags(["Ferrocarril", "  ferrocarril ", "Estación"])
    assert resultado == ["ferrocarril", "estacion"]


def test_normalizar_tags_convierte_a_minusculas():
    """Uppercase → lowercase en todos los casos."""
    from services.tagger import normalizar_tags
    assert normalizar_tags(["HISTORIA", "Historia", "historia"]) == ["historia"]


def test_normalizar_tags_quita_tildes():
    """Las vocales con tilde se normalizan a su equivalente sin tilde."""
    from services.tagger import normalizar_tags
    assert normalizar_tags(["Córdoba"]) == ["cordoba"]
    assert normalizar_tags(["Fundación"]) == ["fundacion"]
    assert normalizar_tags(["año"]) == ["ano"]


def test_normalizar_tags_quita_enye():
    """La ñ se normaliza a n."""
    from services.tagger import normalizar_tags
    resultado = normalizar_tags(["Ñoño", "nono"])
    # "Ñoño" → "nono", "nono" → "nono" → duplicado → solo queda "nono"
    assert resultado == ["nono"]


def test_normalizar_tags_recorta_espacios():
    """Los espacios al inicio y al final se eliminan antes de procesar."""
    from services.tagger import normalizar_tags
    assert normalizar_tags(["  ferrocarril  "]) == ["ferrocarril"]
    assert normalizar_tags(["\t historia \n"]) == ["historia"]


def test_normalizar_tags_elimina_duplicados_mantiene_orden():
    """
    Los duplicados se eliminan; se conserva el orden de primera aparición,
    NO se ordena alfabéticamente.
    """
    from services.tagger import normalizar_tags
    # "Dabbene" antes de "1903" → se mantiene ese orden
    resultado = normalizar_tags(["Dabbene", "1903", "dabbene", "1903"])
    assert resultado == ["dabbene", "1903"]


def test_normalizar_tags_descarta_vacios():
    """Tags que quedan vacíos tras el strip son descartados."""
    from services.tagger import normalizar_tags
    assert normalizar_tags(["", "   ", "\t"]) == []


def test_normalizar_tags_lista_vacia():
    """Lista vacía → lista vacía."""
    from services.tagger import normalizar_tags
    assert normalizar_tags([]) == []


def test_normalizar_tags_no_modifica_sin_acento():
    """Tags ya normalizados no se alteran."""
    from services.tagger import normalizar_tags
    entrada = ["ferrocarril", "1903", "fundacion"]
    assert normalizar_tags(entrada) == entrada


# ═══════════════════════════════════════════════════════════════════════════════
# §2 — LibroIn
# ═══════════════════════════════════════════════════════════════════════════════

def _libro_in_minimo(**overrides):
    """Datos mínimos válidos para LibroIn."""
    from models.libro import LibroIn
    datos = {
        "titulo": "Fundación de Las Varillas",
        "autor": "Varios autores",
        "anio": 1903,
        "fuente_tipo": "primaria",
    }
    datos.update(overrides)
    return LibroIn(**datos)


def test_libro_in_campos_minimos_validos():
    """LibroIn se crea con solo los campos obligatorios."""
    libro = _libro_in_minimo()
    assert libro.titulo == "Fundación de Las Varillas"
    assert libro.autor == "Varios autores"
    assert libro.anio == 1903
    assert libro.fuente_tipo == "primaria"


def test_libro_in_slug_es_none_por_defecto():
    """El slug es opcional; si no se provee es None (el router lo genera)."""
    libro = _libro_in_minimo()
    assert libro.slug is None


def test_libro_in_slug_valido():
    """Un slug en minúsculas con guiones y dígitos es aceptado."""
    libro = _libro_in_minimo(slug="fundacion-las-varillas-1903")
    assert libro.slug == "fundacion-las-varillas-1903"


def test_libro_in_slug_invalido_mayusculas():
    """Un slug con mayúsculas debe fallar con ValidationError."""
    from models.libro import LibroIn
    with pytest.raises(ValidationError) as exc_info:
        LibroIn(
            slug="Fundacion",
            titulo="X", autor="Y", anio=2000, fuente_tipo="primaria",
        )
    assert any("slug" in str(e["loc"]) for e in exc_info.value.errors())


def test_libro_in_slug_invalido_con_espacios():
    """Un slug con espacios debe fallar con ValidationError."""
    from models.libro import LibroIn
    with pytest.raises(ValidationError):
        LibroIn(
            slug="fundacion las varillas",
            titulo="X", autor="Y", anio=2000, fuente_tipo="primaria",
        )


def test_libro_in_slug_invalido_empieza_con_guion():
    """Un slug que empieza con guion debe fallar."""
    from models.libro import LibroIn
    with pytest.raises(ValidationError):
        LibroIn(
            slug="-fundacion",
            titulo="X", autor="Y", anio=2000, fuente_tipo="primaria",
        )


def test_libro_in_slug_invalido_un_solo_caracter():
    """Un slug de un solo carácter no cumple la longitud mínima (2)."""
    from models.libro import LibroIn
    with pytest.raises(ValidationError):
        LibroIn(
            slug="f",
            titulo="X", autor="Y", anio=2000, fuente_tipo="primaria",
        )


def test_libro_in_anio_demasiado_alto():
    """anio > 2100 debe fallar."""
    from models.libro import LibroIn
    with pytest.raises(ValidationError):
        LibroIn(titulo="X", autor="Y", anio=2101, fuente_tipo="primaria")


def test_libro_in_anio_demasiado_bajo():
    """anio < 1800 debe fallar."""
    from models.libro import LibroIn
    with pytest.raises(ValidationError):
        LibroIn(titulo="X", autor="Y", anio=1799, fuente_tipo="primaria")


def test_libro_in_fuente_tipo_invalido():
    """Un fuente_tipo fuera del Literal debe fallar."""
    from models.libro import LibroIn
    with pytest.raises(ValidationError):
        LibroIn(titulo="X", autor="Y", anio=2000, fuente_tipo="terciaria")


def test_libro_in_defaults_de_resumen_y_temas():
    """resumen y temas tienen defaults vacíos."""
    libro = _libro_in_minimo()
    assert libro.resumen == ""
    assert libro.temas == []


def test_libro_in_fuente_tipo_secundaria():
    """fuente_tipo='secundaria' es válido."""
    libro = _libro_in_minimo(fuente_tipo="secundaria")
    assert libro.fuente_tipo == "secundaria"


# ═══════════════════════════════════════════════════════════════════════════════
# §3 — LibroDB
# ═══════════════════════════════════════════════════════════════════════════════

def _libro_db(**overrides):
    """Datos mínimos válidos para LibroDB."""
    from models.libro import LibroDB
    datos = {
        "id": "abc123",           # campo Python, alias de _id en Mongo
        "slug": "fundacion-las-varillas",
        "titulo": "Fundación de Las Varillas",
        "autor": "Varios autores",
        "anio": 1903,
        "fuente_tipo": "primaria",
    }
    datos.update(overrides)
    return LibroDB(**datos)


def test_libro_db_estado_por_defecto_es_borrador():
    """Un libro recién creado tiene estado 'borrador'."""
    libro = _libro_db()
    assert libro.estado == "borrador"


def test_libro_db_hash_texto_es_none_por_defecto():
    """hash_texto es None hasta que se finalice la carga."""
    libro = _libro_db()
    assert libro.hash_texto is None


def test_libro_db_creado_es_datetime():
    """creado se genera automáticamente y es un datetime."""
    libro = _libro_db()
    assert isinstance(libro.creado, datetime)


def test_libro_db_acepta_alias_id_de_mongo():
    """LibroDB puede crearse pasando _id (alias de MongoDB)."""
    from models.libro import LibroDB
    libro = LibroDB(**{
        "_id": "mongo_id_123",
        "slug": "mi-libro",
        "titulo": "Mi Libro",
        "autor": "Autor",
        "anio": 2024,
        "fuente_tipo": "primaria",
    })
    assert libro.id == "mongo_id_123"


def test_libro_db_populate_by_name():
    """LibroDB también acepta 'id' directamente (populate_by_name=True)."""
    libro = _libro_db(id="directo_123")
    assert libro.id == "directo_123"


def test_libro_db_estado_publicado_es_valido():
    """estado='publicado' es un valor válido del Literal."""
    libro = _libro_db(estado="publicado")
    assert libro.estado == "publicado"


def test_libro_db_estado_invalido():
    """Un estado fuera del Literal debe fallar."""
    from models.libro import LibroDB
    with pytest.raises(ValidationError):
        LibroDB(
            id="x", slug="mi-libro", titulo="T", autor="A",
            anio=2024, fuente_tipo="primaria", estado="eliminado",
        )


# ═══════════════════════════════════════════════════════════════════════════════
# §4 — TagueoInfo
# ═══════════════════════════════════════════════════════════════════════════════

def test_tagueo_info_defaults():
    """TagueoInfo tiene origen='automatico' y revisado=False por defecto."""
    from models.fragmento import TagueoInfo
    t = TagueoInfo()
    assert t.origen == "automatico"
    assert t.revisado is False


def test_tagueo_info_manual_revisado():
    """TagueoInfo acepta origen='manual' y revisado=True."""
    from models.fragmento import TagueoInfo
    t = TagueoInfo(origen="manual", revisado=True)
    assert t.origen == "manual"
    assert t.revisado is True


def test_tagueo_info_origen_invalido():
    """origen vacío debe fallar (min_length=1)."""
    from models.fragmento import TagueoInfo
    with pytest.raises(ValidationError):
        TagueoInfo(origen="")


# ═══════════════════════════════════════════════════════════════════════════════
# §5 — FragmentoDB
# ═══════════════════════════════════════════════════════════════════════════════

def _fragmento_db(**overrides):
    """Datos mínimos válidos para FragmentoDB."""
    from models.fragmento import FragmentoDB
    datos = {
        "id": "fundacion_01",
        "libro_id": "abc123",
        "libro_slug": "fundacion-las-varillas",
        "orden": 1,
        "contenido": "Texto del fragmento de prueba.",
    }
    datos.update(overrides)
    return FragmentoDB(**datos)


def test_fragmento_id_formato_valido_con_guion_bajo():
    """Formato estándar '{slug}_{orden:02d}' es válido."""
    f = _fragmento_db(id="fundacion_01")
    assert f.id == "fundacion_01"


def test_fragmento_id_formato_valido_con_guion():
    """id con guion es válido según el regex del contrato."""
    f = _fragmento_db(id="fundacion-las-varillas-01")
    assert f.id == "fundacion-las-varillas-01"


def test_fragmento_id_invalido_empieza_con_guion_bajo():
    """id que empieza con _ no cumple ^[A-Za-z0-9]."""
    from models.fragmento import FragmentoDB
    with pytest.raises(ValidationError) as exc_info:
        FragmentoDB(
            id="_fundacion_01",
            libro_id="x", libro_slug="x", orden=1,
            contenido="texto",
        )
    assert any("id" in str(e["loc"]) for e in exc_info.value.errors())


def test_fragmento_id_invalido_con_espacios():
    """id con espacios no cumple el regex."""
    from models.fragmento import FragmentoDB
    with pytest.raises(ValidationError):
        FragmentoDB(
            id="fundacion 01",
            libro_id="x", libro_slug="x", orden=1,
            contenido="texto",
        )


def test_fragmento_id_invalido_caracteres_especiales():
    """id con @ u otros chars especiales no cumple el regex."""
    from models.fragmento import FragmentoDB
    with pytest.raises(ValidationError):
        FragmentoDB(
            id="fundacion@01",
            libro_id="x", libro_slug="x", orden=1,
            contenido="texto",
        )


def test_fragmento_orden_minimo_es_1():
    """orden=1 es válido (mínimo permitido)."""
    f = _fragmento_db(orden=1)
    assert f.orden == 1


def test_fragmento_orden_cero_es_invalido():
    """orden=0 viola la restricción ge=1."""
    from models.fragmento import FragmentoDB
    with pytest.raises(ValidationError):
        FragmentoDB(
            id="f_01", libro_id="x", libro_slug="x",
            orden=0, contenido="texto",
        )


def test_fragmento_contenido_no_puede_ser_vacio():
    """contenido vacío debe fallar (min_length=1)."""
    from models.fragmento import FragmentoDB
    with pytest.raises(ValidationError):
        FragmentoDB(
            id="f_01", libro_id="x", libro_slug="x",
            orden=1, contenido="",
        )


def test_fragmento_seccion_y_titulo_son_vacios_por_defecto():
    """seccion y titulo tienen default ''."""
    f = _fragmento_db()
    assert f.seccion == ""
    assert f.titulo == ""


def test_fragmento_metadata_acepta_valores_arbitrarios():
    """metadata es un dict libre que acepta cualquier clave/valor."""
    f = _fragmento_db(metadata={"criterio": "histórico", "paginas": [1, 2, 3]})
    assert f.metadata["criterio"] == "histórico"
    assert f.metadata["paginas"] == [1, 2, 3]


def test_fragmento_metadata_default_es_dict_vacio():
    """Por defecto metadata es {} y cada instancia tiene su propio dict."""
    f1 = _fragmento_db()
    f2 = _fragmento_db()
    assert f1.metadata == {}
    f1.metadata["clave"] = "valor"
    assert f2.metadata == {}           # f2 no debe verse afectado (no mutable compartido)


def test_fragmento_tagueo_por_defecto():
    """tagueo tiene defaults de TagueoInfo: origen='automatico', revisado=False."""
    f = _fragmento_db()
    assert f.tagueo.origen == "automatico"
    assert f.tagueo.revisado is False


def test_fragmento_tags_por_defecto_es_lista_vacia():
    """tags es [] por defecto."""
    f = _fragmento_db()
    assert f.tags == []


# ═══════════════════════════════════════════════════════════════════════════════
# §6 — FragmentoOut (representación pública)
# ═══════════════════════════════════════════════════════════════════════════════

def test_fragmento_out_no_expone_libro_id():
    """FragmentoOut no tiene el campo libro_id (es un detalle interno)."""
    from models.fragmento import FragmentoOut
    f = FragmentoOut(
        id="fundacion_01",
        libro_slug="fundacion-las-varillas",
        orden=1,
        contenido="Texto del fragmento.",
    )
    assert not hasattr(f, "libro_id"), "libro_id no debe estar en FragmentoOut"


def test_fragmento_out_campos_minimos():
    """FragmentoOut se crea con id, libro_slug, orden y contenido."""
    from models.fragmento import FragmentoOut
    f = FragmentoOut(
        id="fundacion_02",
        libro_slug="fundacion-las-varillas",
        orden=2,
        contenido="Segundo fragmento.",
    )
    assert f.id == "fundacion_02"
    assert f.libro_slug == "fundacion-las-varillas"
    assert f.orden == 2
