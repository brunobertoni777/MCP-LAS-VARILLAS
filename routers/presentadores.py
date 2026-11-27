"""
routers/presentadores.py
────────────────────────
Conversión de documentos internos a modelos de respuesta HTTP.
"""
from models.libro import LibroDB, LibroOut, LibroAdminOut
from models.fragmento import FragmentoDB, FragmentoOut


def libro_out(libro: LibroDB) -> LibroOut:
    """Construye la representación pública del libro."""
    return LibroOut(
        _id=libro.id,
        slug=libro.slug,
        titulo=libro.titulo,
        autor=libro.autor,
        anio=libro.anio,
        fuente_tipo=libro.fuente_tipo,
        estado=libro.estado,
        resumen=libro.resumen,
        temas=libro.temas,
        creado=libro.creado,
    )


def libro_admin_out(libro: LibroDB) -> LibroAdminOut:
    """Construye la representación administrativa del libro, con hash_texto."""
    return LibroAdminOut(
        _id=libro.id,
        slug=libro.slug,
        titulo=libro.titulo,
        autor=libro.autor,
        anio=libro.anio,
        fuente_tipo=libro.fuente_tipo,
        estado=libro.estado,
        resumen=libro.resumen,
        temas=libro.temas,
        creado=libro.creado,
        hash_texto=libro.hash_texto,
    )


def fragmento_out(fragmento: FragmentoDB) -> FragmentoOut:
    """Construye la representación pública del fragmento (sin libro_id)."""
    return FragmentoOut(
        id=fragmento.id,
        libro_slug=fragmento.libro_slug,
        orden=fragmento.orden,
        seccion=fragmento.seccion,
        titulo=fragmento.titulo,
        contenido=fragmento.contenido,
        tags=fragmento.tags,
        metadata=fragmento.metadata,
        tagueo=fragmento.tagueo,
    )
