/**
 * backoffice/src/api/cliente.js
 * ─────────────────────────────
 * Única puerta de salida HTTP del backoffice (T2).
 *
 * Contrato: rutas exactas de specs/03-endpoints-backend/spec.md, incluida
 * `PATCH /api/admin/fragmentos/{fragmento_id}` (plano, no anidado).
 *
 * La fábrica permite inyectar `fetchImpl` y `obtenerClave` para probar sin
 * red y sin navegador. La clave se lee en cada petición y nunca se registra.
 */

import { API_URL } from "../config.js";
import { ErrorAPI, mensajeParaEstado } from "./errorApi.js";

const CABECERA_CLAVE = "X-Admin-Key";

function codificarParametro(valor) {
  return encodeURIComponent(String(valor));
}

/**
 * @param {{
 *   fetchImpl?: typeof fetch,
 *   obtenerClave?: () => string|null,
 *   baseUrl?: string,
 * }} opciones
 */
export function crearClienteApi({
  fetchImpl = globalThis.fetch,
  obtenerClave = () => null,
  baseUrl = API_URL,
} = {}) {
  async function pedir(ruta, { metodo = "GET", cuerpo } = {}) {
    const clave = typeof obtenerClave === "function" ? obtenerClave() : null;
    if (!clave) {
      throw new ErrorAPI(
        "Ingresá la clave de administrador para operar.",
        { estado: 401, codigo: "SIN_CLAVE" },
      );
    }

    const headers = { [CABECERA_CLAVE]: clave };
    const opciones = { method: metodo, headers };

    if (cuerpo !== undefined) {
      headers["Content-Type"] = "application/json";
      opciones.body = JSON.stringify(cuerpo);
    }

    let respuesta;
    try {
      respuesta = await fetchImpl(`${baseUrl}${ruta}`, opciones);
    } catch {
      throw new ErrorAPI(mensajeParaEstado(0), { estado: 0, codigo: "RED" });
    }

    if (!respuesta.ok) {
      let detalle = null;
      try {
        detalle = await respuesta.json();
      } catch {
        detalle = null;
      }
      throw new ErrorAPI(mensajeParaEstado(respuesta.status), {
        estado: respuesta.status,
        codigo: String(respuesta.status),
        detalle,
      });
    }

    if (respuesta.status === 204) {
      return null;
    }

    try {
      return await respuesta.json();
    } catch {
      return null;
    }
  }

  return {
    listarLibros: () => pedir("/api/admin/libros"),

    obtenerLibro: (slug) => pedir(`/api/admin/libros/${codificarParametro(slug)}`),

    actualizarFragmento: (fragmentoId, cambios) =>
      pedir(`/api/admin/fragmentos/${codificarParametro(fragmentoId)}`, {
        metodo: "PATCH",
        cuerpo: cambios,
      }),

    crearLibro: (datos) =>
      pedir("/api/admin/libros", { metodo: "POST", cuerpo: datos }),

    subirParte: (cargaId, numero, parte) =>
      pedir(
        `/api/admin/cargas/${codificarParametro(cargaId)}/partes/${codificarParametro(numero)}`,
        { metodo: "PUT", cuerpo: parte },
      ),

    estadoCarga: (cargaId) =>
      pedir(`/api/admin/cargas/${codificarParametro(cargaId)}`),

    finalizarCarga: (cargaId, hashSha256) =>
      pedir(`/api/admin/cargas/${codificarParametro(cargaId)}/finalizar`, {
        metodo: "POST",
        cuerpo: { hash_sha256: hashSha256 },
      }),

    publicar: (slug) =>
      pedir(`/api/admin/libros/${codificarParametro(slug)}/publicar`, {
        metodo: "POST",
      }),

    despublicar: (slug) =>
      pedir(`/api/admin/libros/${codificarParametro(slug)}/despublicar`, {
        metodo: "POST",
      }),

    eliminar: (slug) =>
      pedir(`/api/admin/libros/${codificarParametro(slug)}`, {
        metodo: "DELETE",
      }),
  };
}
