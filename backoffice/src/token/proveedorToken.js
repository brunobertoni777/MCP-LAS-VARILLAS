/**
 * backoffice/src/token/proveedorToken.js
 * ──────────────────────────────────────
 * Única pieza que conoce dónde vive la clave X-Admin-Key.
 *
 * Decisión (specs/04-backoffice/plan.md): `sessionStorage`, para poder
 * reanudar una carga tras recargar la página; acotada a la pestaña y borrada
 * al cerrarla. Nunca `localStorage`, nunca en el código y nunca en logs.
 *
 * La fábrica permite inyectar un almacén en los tests (sin navegador).
 */

const CLAVE_ALMACEN = "lasvarillas.adminKey";

/**
 * @param {{ almacen?: { getItem: Function, setItem: Function, removeItem: Function } }} opciones
 */
export function crearProveedorToken({ almacen } = {}) {
  function resolverAlmacen() {
    if (almacen) return almacen;
    if (typeof globalThis.sessionStorage === "undefined") {
      throw new Error("sessionStorage no está disponible en este entorno.");
    }
    return globalThis.sessionStorage;
  }

  function guardarClave(clave) {
    const limpia = String(clave ?? "").trim();
    if (!limpia) return false;
    resolverAlmacen().setItem(CLAVE_ALMACEN, limpia);
    return true;
  }

  function leerClave() {
    const valor = resolverAlmacen().getItem(CLAVE_ALMACEN);
    return valor ? String(valor) : null;
  }

  function olvidarClave() {
    resolverAlmacen().removeItem(CLAVE_ALMACEN);
  }

  return { guardarClave, leerClave, olvidarClave };
}

// Proveedor por defecto de la app: resuelve `sessionStorage` en cada llamada.
const proveedorPorDefecto = crearProveedorToken();

export const guardarClave = (clave) => proveedorPorDefecto.guardarClave(clave);
export const leerClave = () => proveedorPorDefecto.leerClave();
export const olvidarClave = () => proveedorPorDefecto.olvidarClave();
