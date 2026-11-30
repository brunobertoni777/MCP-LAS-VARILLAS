/**
 * backoffice/src/api/errorApi.js
 * ──────────────────────────────
 * Error normalizado de la capa de API. Centraliza los mensajes en español
 * para que las pantallas no tengan que interpretar códigos HTTP.
 *
 * Regla de seguridad: el mensaje nunca incluye la clave X-Admin-Key.
 */

export class ErrorAPI extends Error {
  /**
   * @param {string} mensaje Mensaje legible para el operador.
   * @param {{ estado?: number, codigo?: string|null, detalle?: unknown }} opciones
   */
  constructor(mensaje, { estado = 0, codigo = null, detalle = null } = {}) {
    super(mensaje);
    this.name = "ErrorAPI";
    this.estado = estado;
    this.codigo = codigo;
    this.detalle = detalle;
  }
}

export const MENSAJES_POR_ESTADO = {
  0: "No se pudo conectar con el backend. Verificá que esté corriendo.",
  401: "La clave de administrador no es válida. Volvé a ingresarla.",
  404: "No se encontró el recurso solicitado.",
  409: "La operación entra en conflicto con el estado actual del libro.",
  413: "La parte enviada es demasiado grande para el servidor.",
  422: "Los datos enviados no son válidos. Revisalos e intentá de nuevo.",
  500: "El servidor tuvo un error interno. Intentá de nuevo.",
};

/**
 * Devuelve el mensaje en español para un código HTTP.
 * @param {number} estado
 * @returns {string}
 */
export function mensajeParaEstado(estado) {
  return MENSAJES_POR_ESTADO[estado] ?? "Ocurrió un error inesperado.";
}
