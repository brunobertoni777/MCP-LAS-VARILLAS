"""
tests/test_tagger.py
────────────────────
T3 (Parte 02) — Pruebas unitarias para el protocolo Tagger y ManualTagger.
Cubre el Criterio B7 y la Sección 5.2 del Taller 3:
- Protocolo formal Tagger con método sugerir(fragmento, libro).
- ManualTagger como implementación por defecto (sin llamadas externas).
- Aplicación de sugerencias personalizadas con normalización de tags.
- Resiliencia y tolerancia a fallos: excepciones en el tagger no cancelan la carga.
"""
import pytest
from models.libro import LibroDB
from models.fragmento import FragmentoDB, TagueoInfo
from services.tagger import Tagger, ManualTagger, ejecutar_tagueo_seguro


@pytest.fixture
def libro_ejemplo():
    return LibroDB(
        id="libro_123",
        slug="historia-las-varillas",
        titulo="Historia de Las Varillas",
        autor="Pioneros",
        anio=2024,
        fuente_tipo="primaria",
    )


@pytest.fixture
def fragmento_ejemplo():
    return FragmentoDB(
        id="historia-las-varillas_01",
        libro_id="libro_123",
        libro_slug="historia-las-varillas",
        orden=1,
        seccion="Primeros Pobladores",
        titulo="Primeros Pobladores",
        contenido="En 1900 la población ya se encontraba establecida en torno a las estancias.",
        tags=[],
        metadata={},
        tagueo=TagueoInfo(origen="manual", revisado=False),
    )


def test_manual_tagger_satisface_protocolo():
    """ManualTagger debe satisfacer el protocolo Tagger en runtime."""
    tagger = ManualTagger()
    assert isinstance(tagger, Tagger)


async def test_manual_tagger_devuelve_sugerencias_vacias(fragmento_ejemplo, libro_ejemplo):
    """ManualTagger no realiza inferencias y devuelve sugerencias vacías."""
    tagger = ManualTagger()
    sugerencia = await tagger.sugerir(fragmento_ejemplo, libro_ejemplo)
    assert sugerencia == {} or sugerencia.get("tags") == []


async def test_ejecutar_tagueo_seguro_con_manual_tagger(fragmento_ejemplo, libro_ejemplo):
    """ejecutar_tagueo_seguro con ManualTagger mantiene tags vacíos y revisado=False."""
    tagger = ManualTagger()
    frag_resultado = await ejecutar_tagueo_seguro(tagger, fragmento_ejemplo, libro_ejemplo)

    assert frag_resultado.tags == []
    assert frag_resultado.tagueo.origen == "manual"
    assert frag_resultado.tagueo.revisado is False


async def test_ejecutar_tagueo_seguro_con_estrategia_personalizada(fragmento_ejemplo, libro_ejemplo):
    """Un Tagger personalizado aplica tags normalizados, metadatos y origen."""
    class TaggerReglas:
        nombre = "reglas-regex"

        async def sugerir(self, fragmento, libro) -> dict:
            return {
                "titulo": "Sugerencia: Origen 1900",
                "tags": ["1900", "Población Estable", "  1900  "],
                "metadata": {"criterio": "demografico"},
            }

    tagger = TaggerReglas()
    assert isinstance(tagger, Tagger)

    frag_resultado = await ejecutar_tagueo_seguro(tagger, fragmento_ejemplo, libro_ejemplo)

    assert frag_resultado.titulo == "Sugerencia: Origen 1900"
    # Tags normalizados (minúsculas, sin duplicados, sin tildes)
    assert frag_resultado.tags == ["1900", "poblacion estable"]
    assert frag_resultado.metadata.get("criterio") == "demografico"
    assert frag_resultado.tagueo.origen == "reglas-regex"
    assert frag_resultado.tagueo.revisado is False


async def test_ejecutar_tagueo_seguro_captura_excepciones_sin_cancelar(fragmento_ejemplo, libro_ejemplo):
    """Si el Tagger lanza un error (ej. timeout LLM), no explota y deja constancia del aviso."""
    class TaggerFalla:
        nombre = "ollama-local"

        async def sugerir(self, fragmento, libro) -> dict:
            raise ConnectionError("Ollama fuera de línea o timeout")

    tagger = TaggerFalla()
    frag_resultado = await ejecutar_tagueo_seguro(tagger, fragmento_ejemplo, libro_ejemplo)

    # La carga NO se cancela; fragmento permanece íntegro con tags vacíos
    assert frag_resultado.id == fragmento_ejemplo.id
    assert frag_resultado.tags == []
    assert frag_resultado.tagueo.revisado is False
    assert "aviso_tagueo" in frag_resultado.metadata
    assert "timeout" in frag_resultado.metadata["aviso_tagueo"].lower() or "error" in frag_resultado.metadata["aviso_tagueo"].lower()
