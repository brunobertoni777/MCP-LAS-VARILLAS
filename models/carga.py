"""
models/carga.py
───────────────
Modelos Pydantic v2 para la ingesta y transporte por partes de libros.
Cubre los Criterios B2, B3, B4 y B5:
- IniciarCargaOut: respuesta al crear el borrador inicial.
- ParteCargaIn: transporte de partes con tope máximo del servidor.
- EstadoCargaOut: reporte de partes recibidas para reanudar.
- FinalizarCargaIn: validación del hash SHA-256 de 64 caracteres hex.
"""
from pydantic import BaseModel, Field
from config import settings

HEX_SHA256_REGEX = r"^[0-9a-fA-F]{64}$"


class IniciarCargaOut(BaseModel):
    """Respuesta generada al registrar un libro borrador (POST /api/admin/libros)."""
    libro_id: str
    slug: str
    carga_id: str


class ParteCargaIn(BaseModel):
    """Payload de una parte enviada secuencialmente (PUT /api/admin/cargas/{id}/partes/{n})."""
    total: int = Field(ge=1)
    texto: str = Field(min_length=1, max_length=settings.MAX_PARTE_CHARS)


class EstadoCargaOut(BaseModel):
    """Estado actual de la carga en tránsito para reanudación (GET /api/admin/cargas/{id})."""
    carga_id: str
    total_partes: int = Field(ge=1)
    partes_recibidas: list[int] = Field(default_factory=list)


class FinalizarCargaIn(BaseModel):
    """Payload para solicitud de ensamblado final (POST /api/admin/cargas/{id}/finalizar)."""
    hash_sha256: str = Field(pattern=HEX_SHA256_REGEX)
