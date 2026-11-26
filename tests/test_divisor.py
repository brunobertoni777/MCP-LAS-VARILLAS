"""
tests/test_divisor.py
─────────────────────
T7 (Parte 02) — Pruebas TDD para la función pura dividir_texto (Criterio B1).
Verifica:
  - Texto de 350.000 chars con límite 100.000 genera 4 partes <= 100.000 chars.
  - Prioriza cortes en límites de párrafo (\n\n) o títulos (# / ##).
  - Nunca corta una oración a la mitad.
  - La concatenación exacta de las partes es idéntica al texto original.
"""
from utils.divisor import dividir_texto


def test_texto_menor_al_limite_devuelve_una_sola_parte():
    """Si el texto no supera el límite, devuelve [texto] intacto."""
    texto = "Este es un texto corto.\n\nCon dos párrafos."
    partes = dividir_texto(texto, limite=100_000)
    assert partes == [texto]
    assert "".join(partes) == texto


def test_texto_vacio_devuelve_lista_vacia():
    """Un texto vacío devuelve []."""
    assert dividir_texto("", limite=100_000) == []


def test_texto_350k_genera_4_partes_y_conserva_integridad():
    """
    Criterio B1:
    Dado un texto de 350.000 caracteres y límite 100.000,
    genera 4 partes <= 100.000 chars y ''.join(partes) == original.
    """
    parrafo = "Esta es una oración completa de prueba para rellenar el libro histórico. " * 10 + "\n\n"
    repeticiones = (350_000 // len(parrafo)) + 1
    texto = (parrafo * repeticiones)[:350_000]
    # Aseguramos que termine en punto para no tener frase abierta al final
    texto = texto[:-1] + "."

    partes = dividir_texto(texto, limite=100_000)

    assert len(partes) == 4
    assert all(len(p) <= 100_000 for p in partes)
    assert "".join(partes) == texto


def test_prioriza_corte_en_titulo_markdown():
    """Si hay un título # o ## cerca del límite, corta justo antes del título."""
    bloque1 = ("Oración de relleno para el primer capítulo. " * 20) + "\n\n"
    titulo = "# Capítulo II\n\n"
    bloque2 = "Contenido del segundo capítulo que continúa aquí."
    texto = bloque1 + titulo + bloque2

    # Límite ligeramente menor que bloque1 + titulo + bloque2, pero mayor que bloque1
    limite = len(bloque1) + len(titulo) + 10
    partes = dividir_texto(texto, limite=limite)

    assert len(partes) == 2
    assert partes[0] == bloque1
    assert partes[1].startswith("# Capítulo II")
    assert "".join(partes) == texto


def test_nunca_corta_una_oracion_por_la_mitad():
    """Cuando no hay \\n\\n disponible, corta al final de una oración (. ! ?), nunca a mitad de palabra."""
    oracion = "Primera oración completa. Segunda oración completa. Tercera oración completa."
    partes = dividir_texto(oracion, limite=55)

    assert len(partes) >= 2
    assert all(len(p) <= 55 for p in partes)
    # La primera parte debe terminar en puntuación de fin de oración (o espacio tras ella)
    assert partes[0].rstrip().endswith((".", "!", "?"))
    assert "".join(partes) == oracion
