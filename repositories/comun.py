"""
repositories/comun.py
─────────────────────
Helpers compartidos por las implementaciones de BookRepository.
"""
from models.fragmento import TagueoInfo
from services.tagger import normalizar_tags


def normalizar_cambios_fragmento(campos: dict) -> dict:
    """Normaliza tags y tagueo antes de comparar o persistir un fragmento."""
    cambios = dict(campos)
    if "tags" in cambios:
        cambios["tags"] = normalizar_tags(cambios["tags"])
    if isinstance(cambios.get("tagueo"), TagueoInfo):
        cambios["tagueo"] = cambios["tagueo"].model_dump()
    return cambios
