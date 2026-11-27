"""
models/libro.py
───────────────
Modelos Pydantic v2 para la entidad Libro (LibroIn, LibroOut, LibroDB).
"""
from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


SLUG_REGEX = r"^[a-z0-9][a-z0-9-]*[a-z0-9]$"


class LibroIn(BaseModel):
    """Payload de entrada para creación de libro (POST /api/admin/libros)."""
    titulo: str
    autor: str
    anio: int = Field(ge=1800, le=2100)
    fuente_tipo: Literal["primaria", "secundaria"]
    slug: str | None = Field(default=None, pattern=SLUG_REGEX)
    resumen: str = ""
    temas: list[str] = Field(default_factory=list)


class LibroOut(BaseModel):
    """Representación pública del libro (GET /api/libros)."""
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(alias="_id", serialization_alias="id")
    slug: str
    titulo: str
    autor: str
    anio: int
    fuente_tipo: Literal["primaria", "secundaria"]
    estado: Literal["borrador", "publicado"]
    resumen: str = ""
    temas: list[str] = Field(default_factory=list)
    creado: datetime


class LibroAdminOut(LibroOut):
    """Representación administrativa del libro; incluye hash_texto."""
    hash_texto: str | None = None


class LibroDB(BaseModel):
    """Documento persistido en MongoDB (colección 'libros')."""
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(alias="_id")
    slug: str = Field(pattern=SLUG_REGEX)
    titulo: str
    autor: str
    anio: int = Field(ge=1800, le=2100)
    fuente_tipo: Literal["primaria", "secundaria"]
    estado: Literal["borrador", "publicado"] = "borrador"
    resumen: str = ""
    temas: list[str] = Field(default_factory=list)
    hash_texto: str | None = None
    creado: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
