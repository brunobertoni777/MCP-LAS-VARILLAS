"""
tests/test_fragmentador.py
──────────────────────────
T2 (Parte 02) — Pruebas unitarias para el fragmentador semántico puro.
Cubre el Criterio B6 y la Sección 5.1 del Taller 3:
- Respeto estricto de títulos # y ## como inicio de secciones.
- Bloques de ~800 a 1500 caracteres sin cortar frases.
- Fusión de fragmentos residuales (< 300 caracteres) con el bloque contiguo.
- Casos borde: texto sin títulos # y párrafos largos (> 1500 chars).
- Generación correlativa de id ({slug}_{orden:02d}) y orden >= 1.
"""
import pytest
from services.fragmentador import fragmentar_texto
from models.fragmento import FragmentoDB


def _generar_parrafo(longitud: int, prefijo: str = "Palabra") -> str:
    """Genera un párrafo continuo formado por oraciones de prueba."""
    oracion = f"{prefijo} con contenido histórico verificado. "
    repeticiones = (longitud // len(oracion)) + 1
    texto = (oracion * repeticiones)[:longitud].strip()
    if not texto.endswith("."):
        texto += "."
    return texto


def test_fragmentador_genera_ids_y_orden_correlativo():
    """Los fragmentos deben tener id {slug}_{orden:02d} empezando en 01 y orden 1, 2, ..."""
    texto = (
        "# Capítulo 1\n\n"
        + _generar_parrafo(900, "Párrafo A")
        + "\n\n# Capítulo 2\n\n"
        + _generar_parrafo(900, "Párrafo B")
    )
    fragmentos = fragmentar_texto(texto, libro_slug="historia-varillas")

    assert len(fragmentos) == 2
    assert fragmentos[0].id == "historia-varillas_01"
    assert fragmentos[0].orden == 1
    assert fragmentos[1].id == "historia-varillas_02"
    assert fragmentos[1].orden == 2
    assert isinstance(fragmentos[0], FragmentoDB)


def test_fragmentador_respeta_titulos_como_seccion():
    """Cada título # o ## debe iniciar un nuevo fragmento con su nombre en 'seccion'."""
    texto = (
        "# Origen de 1900\n\n"
        + _generar_parrafo(900, "Párrafo sobre 1900")
        + "\n\n## Teoría del Ferrocarril 1904\n\n"
        + _generar_parrafo(900, "Párrafo sobre 1904")
    )
    fragmentos = fragmentar_texto(texto, libro_slug="origenes")

    assert len(fragmentos) >= 2
    assert fragmentos[0].seccion == "Origen de 1900"
    assert fragmentos[1].seccion == "Teoría del Ferrocarril 1904"


def test_fragmentador_agrupa_parrafos_en_rango_800_a_1500():
    """Párrafos cortos dentro de una misma sección se agrupan hasta alcanzar ~800-1500 caracteres."""
    # 4 párrafos de 300 chars cada uno = 1200 chars en total
    p1 = _generar_parrafo(300, "Oración primera")
    p2 = _generar_parrafo(300, "Oración segunda")
    p3 = _generar_parrafo(300, "Oración tercera")
    p4 = _generar_parrafo(300, "Oración cuarta")
    texto = f"# Sección Única\n\n{p1}\n\n{p2}\n\n{p3}\n\n{p4}"

    fragmentos = fragmentar_texto(texto, libro_slug="test-agrupacion")

    # Los 4 párrafos deben caber en 1 solo fragmento de ~1200 caracteres (dentro de 800-1500)
    assert len(fragmentos) == 1
    assert 800 <= len(fragmentos[0].contenido) <= 1500
    assert p1 in fragmentos[0].contenido
    assert p4 in fragmentos[0].contenido


def test_fragmentador_nunca_corta_a_mitad_de_frase():
    """Los fragmentos deben terminar siempre en un signo de puntuación final (. ! ?)."""
    # Creamos un texto largo de 2800 caracteres continuos con oraciones bien definidas
    oraciones = [f"Esta es la oración informativa número {i} de la prueba." for i in range(50)]
    texto = "# Crónica\n\n" + " ".join(oraciones)

    fragmentos = fragmentar_texto(texto, libro_slug="frases")
    assert len(fragmentos) > 1

    for f in fragmentos:
        contenido_limpio = f.contenido.strip()
        # Debe terminar en punto o cierre de oración, nunca en una palabra cortada
        assert contenido_limpio[-1] in {".", "!", "?"}, (
            f"El fragmento {f.id} termina sin puntuación de cierre: '{contenido_limpio[-20:]}'"
        )


def test_fragmentador_une_bloque_residual_menor_a_300_chars():
    """Un residuo final de < 300 caracteres se fusiona con el fragmento previo de su sección."""
    p_principal = _generar_parrafo(950, "Cuerpo principal")
    p_residual = "Nota final muy corta de apenas cincuenta caracteres."  # ~52 chars
    texto = f"# Capítulo Uno\n\n{p_principal}\n\n{p_residual}"

    fragmentos = fragmentar_texto(texto, libro_slug="residual")

    # En vez de crear un segundo fragmento diminuto de 52 chars, se une con el anterior
    assert len(fragmentos) == 1
    assert p_residual in fragmentos[0].contenido


def test_fragmentador_sin_titulos_markdown():
    """Si el texto no tiene títulos # o ##, se fragmenta limpiamente asignando sección por defecto."""
    p1 = _generar_parrafo(850, "Texto llano 1")
    p2 = _generar_parrafo(850, "Texto llano 2")
    texto = f"{p1}\n\n{p2}"

    fragmentos = fragmentar_texto(texto, libro_slug="sin-titulos")

    assert len(fragmentos) == 2
    assert fragmentos[0].id == "sin-titulos_01"
    assert fragmentos[1].id == "sin-titulos_02"
    # Ambos fragmentos conservan su texto íntegro
    assert p1 in fragmentos[0].contenido
    assert p2 in fragmentos[1].contenido


def test_fragmentador_parrafo_gigante_mayor_a_1500_chars():
    """Un solo párrafo enorme (> 1500 chars) debe dividirse por oraciones respetando los límites."""
    oraciones = [f"Oración {i} con datos sobre el ferrocarril y las estancias pioneras." for i in range(35)]
    parrafo_gigante = " ".join(oraciones)  # ~2400 caracteres sin saltos de línea
    assert len(parrafo_gigante) > 2000

    texto = f"# Sección Gigante\n\n{parrafo_gigante}"
    fragmentos = fragmentar_texto(texto, libro_slug="parrafo-gigante")

    assert len(fragmentos) >= 2
    for f in fragmentos:
        # Ningún fragmento debe exceder de forma desmedida el límite superior
        assert len(f.contenido) <= 1600
        assert f.contenido.strip().endswith(".")
