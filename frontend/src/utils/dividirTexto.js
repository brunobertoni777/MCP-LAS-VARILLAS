/**
 * frontend/src/utils/dividirTexto.js
 * ────────────────────────────────────
 * Función pura de particionado de texto en cliente (Criterio B1).
 * Espejo exacto de utils/divisor.py.
 */

function encontrarPuntoCorte(segmento) {
  // 1. Título Markdown (\n# o \n##)
  const regexTitulo = /\n(?=#{1,2}\s)/g;
  let match;
  let ultimoTitulo = -1;
  while ((match = regexTitulo.exec(segmento)) !== null) {
    ultimoTitulo = match.index + 1;
  }
  if (ultimoTitulo > 0) return ultimoTitulo;

  // 2. Límite de párrafo (\n\n)
  const posParrafo = segmento.lastIndexOf("\n\n");
  if (posParrafo > 0) return posParrafo + 2;

  // 3. Fin de oración (. ! ? seguido de whitespace)
  const regexOracion = /[.!?](?=\s)/g;
  let ultimaOracion = -1;
  while ((match = regexOracion.exec(segmento)) !== null) {
    ultimaOracion = match.index + 1;
  }
  if (ultimaOracion > 0) return ultimaOracion;

  // 4. Último espacio en blanco
  const posEspacio = segmento.lastIndexOf(" ");
  if (posEspacio > 0) return posEspacio + 1;

  // 5. Fallback
  return segmento.length;
}

/**
 * Divide `texto` en partes de longitud <= `limite`, priorizando límites de
 * títulos (# / ##), párrafos (\n\n) y oraciones, sin cortar frases a la mitad.
 * Garantiza que partes.join("") === texto.
 *
 * @param {string} texto
 * @param {number} [limite=100000]
 * @returns {string[]}
 */
export function dividirTexto(texto, limite = 100_000) {
  if (!texto) return [];
  if (limite <= 0) throw new Error("El límite debe ser mayor a 0.");
  if (texto.length <= limite) return [texto];

  const partes = [];
  let inicio = 0;
  const total = texto.length;

  while (inicio < total) {
    if (total - inicio <= limite) {
      partes.push(texto.slice(inicio));
      break;
    }

    const segmento = texto.slice(inicio, inicio + limite);
    let corte = encontrarPuntoCorte(segmento);
    if (corte <= 0) corte = segmento.length;

    partes.push(texto.slice(inicio, inicio + corte));
    inicio += corte;
  }

  return partes;
}
