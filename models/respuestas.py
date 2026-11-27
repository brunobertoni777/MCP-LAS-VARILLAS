"""
models/respuestas.py
────────────────────
Modelos Pydantic de respuesta para los endpoints de la Parte 03.
"""
from typing import Literal

from pydantic import BaseModel

from models.libro import LibroOut, LibroAdminOut
from models.fragmento import FragmentoOut


class LibroDetalleOut(BaseModel):
    """Detalle público de un libro y sus fragmentos."""
    libro: LibroOut
    fragmentos: list[FragmentoOut]


class LibroDetalleAdminOut(BaseModel):
    """Detalle administrativo de un libro y sus fragmentos."""
    libro: LibroAdminOut
    fragmentos: list[FragmentoOut]


class FragmentoEditadoOut(BaseModel):
    """Respuesta del PATCH de un fragmento."""
    fragmento: FragmentoOut
    version: int


class TransicionLibroOut(BaseModel):
    """Respuesta de publicar/despublicar un libro."""
    ok: bool
    slug: str
    estado: Literal["borrador", "publicado"]
    version: int


class EliminarLibroOut(BaseModel):
    """Respuesta del DELETE de un libro."""
    ok: bool
    slug: str
    version: int
