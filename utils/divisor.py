"""
utils/divisor.py
────────────────
Función pura de particionado de texto en cliente (Criterio B1).
Espejo exacto de frontend/src/utils/dividirTexto.js.
"""
import re


def _encontrar_punto_corte(segmento: str) -> int:
    """
    Busca el mejor punto de corte dentro de `segmento` (cuya longitud <= limite):
    1. Inicio de título Markdown (# o ##) precedido por salto de línea.
    2. Límite de párrafo (\\n\\n).
    3. Fin de oración (. ! ? seguido de espacio o salto de línea).
    4. Último espacio en blanco.
    5. Fallback: longitud completa del segmento.
    """
    # 1. Título Markdown (\n# o \n##)
    matches_titulo = list(re.finditer(r"\n(?=#{1,2}\s)", segmento))
    if matches_titulo:
        pos = matches_titulo[-1].start() + 1  # incluye el \n en la parte actual
        if pos > 0:
            return pos

    # 2. Límite de párrafo (\n\n)
    pos_parrafo = segmento.rfind("\n\n")
    if pos_parrafo > 0:
        return pos_parrafo + 2  # incluye \n\n en la parte actual

    # 3. Fin de oración (. ! ? seguido de whitespace)
    matches_oracion = list(re.finditer(r"[.!?](?=\s)", segmento))
    if matches_oracion:
        return matches_oracion[-1].end()

    # 4. Último espacio en blanco
    pos_espacio = segmento.rfind(" ")
    if pos_espacio > 0:
        return pos_espacio + 1

    # 5. Fallback
    return len(segmento)


def dividir_texto(texto: str, limite: int = 100_000) -> list[str]:
    """
    Divide `texto` en partes de longitud <= `limite`, priorizando límites de
    títulos (# / ##), párrafos (\\n\\n) y oraciones, sin cortar frases a la mitad.
    Garantiza que ''.join(partes) == texto.
    """
    if not texto:
        return []
    if limite <= 0:
        raise ValueError("El límite debe ser mayor a 0.")
    if len(texto) <= limite:
        return [texto]

    partes: list[str] = []
    inicio = 0
    total = len(texto)

    while inicio < total:
        if total - inicio <= limite:
            partes.append(texto[inicio:])
            break

        segmento = texto[inicio : inicio + limite]
        corte = _encontrar_punto_corte(segmento)
        if corte <= 0:
            corte = len(segmento)

        partes.append(texto[inicio : inicio + corte])
        inicio += corte

    return partes
