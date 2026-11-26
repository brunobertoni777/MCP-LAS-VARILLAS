"""
services/fragmentador.py
────────────────────────
Fragmentador semántico puro para textos de libros históricos.
Cubre el Criterio B6:
- Respeta títulos # y ## como límites de sección.
- Agrupa párrafos en fragmentos de ~800 a 1500 caracteres sin cortar oraciones.
- Fusiona fragmentos residuales (< 300 caracteres) con el vecino previo.
- Genera IDs correlativos con formato {slug}_{orden:02d}.
"""
import re
from models.fragmento import FragmentoDB, TagueoInfo


def _separar_en_oraciones(parrafo: str) -> list[str]:
    """Divide un párrafo en oraciones respetando signos de puntuación final."""
    # Corta tras punto, exclamación o interrogación seguido de espacio o fin de cadena
    partes = re.split(r"(?<=[.!?])\s+", parrafo.strip())
    return [p.strip() for p in partes if p.strip()]


def _dividir_seccion_en_bloques(
    contenido_seccion: str,
    min_chars: int = 800,
    max_chars: int = 1500,
) -> list[str]:
    """
    Divide el contenido de una sección en fragmentos de 800-1500 caracteres,
    agrupando párrafos y cortando por oraciones si un párrafo excede max_chars.
    """
    parrafos_crudos = [p.strip() for p in re.split(r"\n\s*\n", contenido_seccion) if p.strip()]
    if not parrafos_crudos:
        return []

    # Descomponer párrafos gigantes en unidades atómicas (párrafos u oraciones)
    unidades: list[str] = []
    for p in parrafos_crudos:
        if len(p) > max_chars:
            oraciones = _separar_en_oraciones(p)
            unidades.extend(oraciones)
        else:
            unidades.append(p)

    chunks: list[str] = []
    chunk_actual: list[str] = []

    for unidad in unidades:
        longitud_actual = sum(len(u) for u in chunk_actual) + max(0, (len(chunk_actual) - 1) * 2)
        separador = "\n\n" if not chunk_actual or "\n" in unidad else " "
        longitud_agregada = len(separador) + len(unidad) if chunk_actual else len(unidad)

        if longitud_actual + longitud_agregada <= max_chars:
            chunk_actual.append(unidad)
        else:
            if chunk_actual:
                chunks.append("\n\n".join(chunk_actual))
            chunk_actual = [unidad]

    if chunk_actual:
        texto_final = "\n\n".join(chunk_actual)
        # Si el último fragmento de la sección es residual (< 300 chars) y ya hay uno previo
        if chunks and len(texto_final) < 300:
            chunks[-1] += "\n\n" + texto_final
        else:
            chunks.append(texto_final)

    return chunks


def fragmentar_texto(
    texto: str,
    libro_slug: str,
    libro_id: str = "",
    min_chars: int = 800,
    max_chars: int = 1500,
) -> list[FragmentoDB]:
    """
    Función pura de fragmentación semántica:
    1. Detecta secciones por encabezados Markdown (# y ##).
    2. Divide cada sección respetando límites de párrafo y oración.
    3. Construye y retorna la lista de objetos FragmentoDB correlativos.
    """
    texto_normalizado = texto.replace("\r\n", "\n").strip()
    if not texto_normalizado:
        return []

    lineas = texto_normalizado.split("\n")
    secciones: list[tuple[str, list[str]]] = []
    seccion_actual = ""
    lineas_seccion: list[str] = []

    patron_titulo = re.compile(r"^#{1,6}\s+(.+)$")

    for linea in lineas:
        match_titulo = patron_titulo.match(linea.strip())
        if match_titulo:
            # Guardamos la sección previa si contenía texto
            if lineas_seccion or seccion_actual:
                secciones.append((seccion_actual, lineas_seccion))
            seccion_actual = match_titulo.group(1).strip()
            lineas_seccion = []
        else:
            lineas_seccion.append(linea)

    if lineas_seccion or seccion_actual:
        secciones.append((seccion_actual, lineas_seccion))

    fragmentos_resultado: list[FragmentoDB] = []
    orden_correlativo = 1

    for nombre_seccion, lineas_sec in secciones:
        texto_seccion = "\n".join(lineas_sec).strip()
        if not texto_seccion:
            continue

        bloques = _dividir_seccion_en_bloques(
            texto_seccion,
            min_chars=min_chars,
            max_chars=max_chars,
        )

        for bloque in bloques:
            frag_id = f"{libro_slug}_{orden_correlativo:02d}"
            # Título del fragmento: nombre de la sección o primeras palabras
            titulo_frag = nombre_seccion or bloque.split("\n")[0][:80].strip()

            fragmento = FragmentoDB(
                id=frag_id,
                libro_id=libro_id,
                libro_slug=libro_slug,
                orden=orden_correlativo,
                seccion=nombre_seccion,
                titulo=titulo_frag,
                contenido=bloque,
                tags=[],
                metadata={},
                tagueo=TagueoInfo(origen="manual", revisado=False),
            )
            fragmentos_resultado.append(fragmento)
            orden_correlativo += 1

    return fragmentos_resultado
