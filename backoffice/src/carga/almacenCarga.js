/**
 * backoffice/src/carga/almacenCarga.js
 * ────────────────────────────────────
 * Persistencia mínima de la carga en curso para poder reanudar tras recargar.
 *
 * Se guarda solo `{ carga_id, slug }` en `sessionStorage` (misma pestaña, se
 * borra al cerrarla). No guarda el texto del libro ni la clave admin.
 */

const CLAVE = "lasvarillas.carga";

function almacen() {
  return typeof globalThis.sessionStorage === "undefined"
    ? null
    : globalThis.sessionStorage;
}

/**
 * @param {{ carga_id: string, slug: string, libro_id?: string }} carga
 * @returns {boolean} `true` si se pudo guardar.
 */
export function guardarCargaEnSesion(carga) {
  const destino = almacen();
  if (!destino) return false;
  destino.setItem(CLAVE, JSON.stringify(carga));
  return true;
}

/**
 * @returns {{ carga_id: string, slug: string, libro_id?: string } | null}
 */
export function leerCargaDeSesion() {
  const origen = almacen();
  if (!origen) return null;

  try {
    const valor = origen.getItem(CLAVE);
    return valor ? JSON.parse(valor) : null;
  } catch {
    return null;
  }
}

export function olvidarCargaDeSesion() {
  almacen()?.removeItem(CLAVE);
}
