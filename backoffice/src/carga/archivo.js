/**
 * backoffice/src/carga/archivo.js
 * ───────────────────────────────
 * T4 — Análisis puro de un archivo .txt antes de enviarlo (criterio C1).
 *
 * No toca el DOM ni el sistema de archivos: recibe `{ nombre, texto }` ya
 * leídos por la pantalla. La división se delega en la utilidad compartida
 * `frontend/src/utils/dividirTexto.js` (no se duplica).
 */

import { dividirTexto } from "../../../frontend/src/utils/dividirTexto.js";
import { LIMITE_PARTE } from "../config.js";

const EXTENSION_PERMITIDA = /\.txt$/i;

export class ErrorArchivo extends Error {
  constructor(mensaje) {
    super(mensaje);
    this.name = "ErrorArchivo";
  }
}

/**
 * @param {number} bytes
 * @returns {string} Tamaño legible, por ejemplo "512 B", "12.3 KB" o "1.4 MB".
 */
export function formatearBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/**
 * Analiza el archivo y devuelve lo que la vista previa necesita.
 *
 * @param {{ nombre: string, texto: string }} archivo
 * @returns {{
 *   nombre: string,
 *   bytes: number,
 *   tamanoLegible: string,
 *   totalPartes: number,
 *   avisoCodificacion: boolean,
 *   partes: string[],
 * }}
 */
export function analizarArchivo({ nombre, texto }) {
  if (typeof nombre !== "string" || !EXTENSION_PERMITIDA.test(nombre.trim())) {
    throw new ErrorArchivo("Solo se permiten archivos con extensión .txt.");
  }

  const contenido = typeof texto === "string" ? texto : "";
  const sinBom = contenido.startsWith("\uFEFF") ? contenido.slice(1) : contenido;

  if (!sinBom.trim()) {
    throw new ErrorArchivo("El archivo está vacío o solo tiene espacios en blanco.");
  }

  const bytes = new TextEncoder().encode(contenido).length;
  const partes = dividirTexto(contenido, LIMITE_PARTE);

  return {
    nombre,
    bytes,
    tamanoLegible: formatearBytes(bytes),
    totalPartes: partes.length,
    avisoCodificacion: contenido.startsWith("\uFEFF") || contenido.includes("\uFFFD"),
    partes,
  };
}
