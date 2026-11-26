"""
models/fragmento.py
───────────────────
Modelos Pydantic v2 para la entidad Fragmento y su información de tagueo.
"""
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field


FRAGMENTO_ID_REGEX = r"^[A-Za-z0-9][A-Za-z0-9_-]*$"


class TagueoInfo(BaseModel):
    """Información de auditoría sobre cómo se generaron los tags."""
    origen: str = Field(default="automatico", min_length=1)
    revisado: bool = False


class FragmentoIn(BaseModel):
    """Payload para edición de fragmentos (PATCH)."""
    titulo: str | None = None
    seccion: str | None = None
    contenido: str | None = None
    tags: list[str] | None = None
    metadata: dict[str, Any] | None = None
    tagueo: TagueoInfo | None = None


class FragmentoOut(BaseModel):
    """Representación pública del fragmento (no expone libro_id interno)."""
    id: str = Field(pattern=FRAGMENTO_ID_REGEX)
    libro_slug: str
    orden: int = Field(ge=1)
    seccion: str = ""
    titulo: str = ""
    contenido: str = Field(min_length=1)
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    tagueo: TagueoInfo = Field(default_factory=TagueoInfo)


class FragmentoDB(BaseModel):
    """Documento persistido en MongoDB (colección 'fragmentos')."""
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(pattern=FRAGMENTO_ID_REGEX)
    libro_id: str
    libro_slug: str
    orden: int = Field(ge=1)
    seccion: str = ""
    titulo: str = ""
    contenido: str = Field(min_length=1)
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    tagueo: TagueoInfo = Field(default_factory=TagueoInfo)
