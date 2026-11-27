"""
tests/ayudas.py
───────────────
Fábricas y utilidades compartidas para los tests de la Parte 03.
No abren conexiones ni dependen de MongoDB real.
"""
from datetime import datetime, timezone

from models.libro import LibroDB
from models.fragmento import FragmentoDB, TagueoInfo


def crear_libro_db(
    slug: str = "libro-prueba",
    estado: str = "borrador",
    creado: datetime | None = None,
    hash_texto: str | None = None,
    titulo: str | None = None,
    autor: str = "Autor de Prueba",
    anio: int = 2024,
    fuente_tipo: str = "primaria",
    resumen: str = "",
    temas: list[str] | None = None,
    libro_id: str | None = None,
) -> LibroDB:
    """Crea un LibroDB válido con valores por defecto para tests."""
    return LibroDB(
        _id=libro_id if libro_id is not None else f"id-{slug}",
        slug=slug,
        titulo=titulo if titulo is not None else slug.replace("-", " ").title(),
        autor=autor,
        anio=anio,
        fuente_tipo=fuente_tipo,
        estado=estado,
        resumen=resumen,
        temas=temas if temas is not None else [],
        hash_texto=hash_texto,
        creado=creado if creado is not None else datetime(2024, 1, 1, tzinfo=timezone.utc),
    )


def crear_fragmento_db(
    id: str = "fragmento_01",
    libro_slug: str = "libro-prueba",
    orden: int = 1,
    contenido: str = "Texto del fragmento.",
    titulo: str = "",
    seccion: str = "",
    tags: list[str] | None = None,
    metadata: dict | None = None,
    tagueo: TagueoInfo | None = None,
    libro_id: str | None = None,
) -> FragmentoDB:
    """Crea un FragmentoDB válido con valores por defecto para tests."""
    return FragmentoDB(
        id=id,
        libro_id=libro_id if libro_id is not None else f"id-{libro_slug}",
        libro_slug=libro_slug,
        orden=orden,
        titulo=titulo,
        seccion=seccion,
        contenido=contenido,
        tags=tags if tags is not None else [],
        metadata=metadata if metadata is not None else {},
        tagueo=tagueo if tagueo is not None else TagueoInfo(),
    )


def sembrar_libro(repo, libro: LibroDB, fragmentos: tuple = ()) -> None:
    """Siembra directamente un libro y sus fragmentos en un FakeBookRepository."""
    repo.libros[libro.slug] = libro
    for fragmento in fragmentos:
        repo.fragmentos[fragmento.id] = fragmento
