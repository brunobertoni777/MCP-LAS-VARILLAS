"""
routers/publico.py
──────────────────
Catálogo público de solo lectura (Parte 03, criterios C9/C10/C11).

Rutas sin autenticación:
- GET /api/libros: listado de libros publicados.
- GET /api/libros/{slug}: detalle de un libro publicado con sus fragmentos.

Nunca expone `hash_texto` ni `_id`; los borradores no se filtran:
un borrador y un slug inexistente responden `404` con el mismo `detail`.
"""
from fastapi import APIRouter, Depends, HTTPException, status

from models.libro import LibroOut
from models.respuestas import LibroDetalleOut
from repositories.base import BookRepository
from routers.deps import get_repo
from routers.presentadores import libro_out

router = APIRouter(prefix="/api", tags=["público"])


@router.get("/libros", response_model=list[LibroOut])
async def listar_libros_publicos(
    repo: BookRepository = Depends(get_repo),
) -> list[LibroOut]:
    """Devuelve solo libros publicados, `creado` desc y `slug` asc, sin `hash_texto`."""
    libros = await repo.listar_libros("publicado")
    return [libro_out(libro) for libro in libros]


@router.get("/libros/{slug}", response_model=LibroDetalleOut)
async def obtener_libro_publico(
    slug: str,
    repo: BookRepository = Depends(get_repo),
) -> LibroDetalleOut:
    """Detalle público de un libro publicado y sus fragmentos por `orden`.

    Un libro en borrador y un slug inexistente responden `404` con el mismo
    `detail` para no filtrar la existencia de borradores.
    """
    libro = await repo.obtener_libro(slug)
    if libro is None or libro.estado != "publicado":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Libro no encontrado.",
        )

    fragmentos = await repo.listar_fragmentos(slug)
    return LibroDetalleOut(
        libro=libro_out(libro),
        fragmentos=fragmentos,
    )
