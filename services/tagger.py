"""
services/tagger.py
──────────────────
Lógica de normalización y protocolo de tagueo semántico.
Cubre el Criterio A2 (normalizar_tags) y B7 (Protocolo Tagger y ManualTagger).
"""
import unicodedata
import logging
from typing import Protocol, runtime_checkable, Any
from models.libro import LibroDB
from models.fragmento import FragmentoDB, TagueoInfo

logger = logging.getLogger("tagger")


def _normalizar_un_tag(tag: str) -> str:
    """
    Normaliza un tag individual:
    1. Recorta espacios en extremos.
    2. Pasa a minúsculas.
    3. Quita tildes, diacríticos y convierte 'ñ' en 'n' (NFD -> filtra categoría 'Mn').
    """
    s = tag.strip().lower()
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s


def normalizar_tags(tags: list[str]) -> list[str]:
    """
    Normaliza una lista de tags cumpliendo el criterio A2:
    - Minúsculas
    - Sin acentos / tildes
    - Sin espacios sobrantes
    - Sin duplicados, manteniendo el orden de primera aparición
    - Descarta tags que resulten vacíos
    """
    vistos = set()
    resultado = []
    for tag in tags:
        norm = _normalizar_un_tag(tag)
        if norm and norm not in vistos:
            vistos.add(norm)
            resultado.append(norm)
    return resultado


@runtime_checkable
class Tagger(Protocol):
    """
    Protocolo formal para estrategias de sugerencia de tags y metadatos.
    Punto de extensión desacoplado (Criterio B7).
    """
    async def sugerir(self, fragmento: FragmentoDB, libro: LibroDB) -> dict[str, Any]:
        """Retorna un dict opcional con: {'titulo'?, 'tags'?, 'metadata'?}."""
        ...


class ManualTagger:
    """Implementación por defecto: no sugiere nada, deja tags vacíos para revisión manual."""
    nombre: str = "manual"

    async def sugerir(self, fragmento: FragmentoDB, libro: LibroDB) -> dict[str, Any]:
        return {}


async def ejecutar_tagueo_seguro(
    tagger: Tagger,
    fragmento: FragmentoDB,
    libro: LibroDB,
) -> FragmentoDB:
    """
    Ejecuta el tagger de forma resiliente (Criterio B7):
    - Si el tagger sugiere datos, se aplican normalizados y con revisado=False.
    - Si el tagger lanza una excepción o falla, se atrapa el error, se anota en metadata
      y el fragmento queda sin tags pero íntegro. NUNCA cancela ni bloquea la carga.
    """
    nombre_estrategia = getattr(tagger, "nombre", type(tagger).__name__.lower())

    try:
        sugerencias = await tagger.sugerir(fragmento, libro) or {}
    except Exception as e:
        logger.warning(
            f"Fallo en estrategia Tagger '{nombre_estrategia}' para fragmento {fragmento.id}: {e}"
        )
        metadata_copia = dict(fragmento.metadata)
        metadata_copia["aviso_tagueo"] = f"Error en sugerencia automática ({nombre_estrategia}): {str(e)}"
        return fragmento.model_copy(
            update={
                "metadata": metadata_copia,
                "tagueo": TagueoInfo(origen="manual", revisado=False),
            }
        )

    nuevos_tags = normalizar_tags(sugerencias.get("tags", fragmento.tags))
    nuevo_titulo = sugerencias.get("titulo") or fragmento.titulo

    metadata_actualizada = dict(fragmento.metadata)
    if "metadata" in sugerencias and isinstance(sugerencias["metadata"], dict):
        metadata_actualizada.update(sugerencias["metadata"])

    return fragmento.model_copy(
        update={
            "titulo": nuevo_titulo,
            "tags": nuevos_tags,
            "metadata": metadata_actualizada,
            "tagueo": TagueoInfo(origen=nombre_estrategia, revisado=False),
        }
    )
