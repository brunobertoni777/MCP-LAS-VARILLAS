/**
 * backoffice/src/libros/accionesLibro.js
 * ──────────────────────────────────────
 * T10 — Acciones de estado de un libro (C4): publicar, despublicar y eliminar.
 * Sin React y sin DOM: la confirmación se inyecta (`confirmar`), igual que la
 * API y la recarga de la lista, para poder probar todo sin navegador.
 *
 * Regla: la lista no se actualiza de forma optimista. Tras una mutación
 * exitosa se vuelve a pedir `listarLibros` al servidor; si falla, se muestra
 * el motivo y la lista queda como estaba.
 */

/**
 * Mensaje visible de un error de mutación. Prefiere el `detail` del backend
 * (por ejemplo el motivo concreto de un `409`) y cae al mensaje de la API.
 * @param {unknown} error
 * @returns {string}
 */
export function mensajeDeAccion(error) {
  const detalle = error?.detalle?.detail;
  if (typeof detalle === "string" && detalle.trim()) return detalle;
  return error?.message ?? "Ocurrió un error inesperado.";
}

/**
 * Confirmación por defecto en el navegador. En tests se inyecta un doble.
 * @param {string} mensaje
 * @returns {boolean}
 */
function confirmarNativo(mensaje) {
  if (typeof window === "undefined" || typeof window.confirm !== "function") {
    return true;
  }
  return window.confirm(mensaje);
}

const MENSAJES_OK = {
  publicar: "El libro quedó publicado.",
  despublicar: "El libro volvió a borrador.",
  eliminar: "El libro y sus fragmentos se eliminaron.",
};

/**
 * @param {{
 *   api: { publicar: Function, despublicar: Function, eliminar: Function, listarLibros?: Function },
 *   despachar: (evento: { tipo: string, [clave: string]: unknown }) => void,
 *   obtenerEstado: () => typeof import("./maquinaLibros.js").estadoInicialLibros,
 *   recargar: () => Promise<unknown>,
 *   alVolverAClave?: () => void,
 *   confirmar?: (mensaje: string) => boolean,
 * }} opciones
 */
export function crearAccionesLibro({
  api,
  despachar,
  obtenerEstado,
  recargar,
  alVolverAClave = () => {},
  confirmar = confirmarNativo,
}) {
  function tituloDe(slug) {
    const libro = (obtenerEstado().libros ?? []).find(
      (candidato) => candidato.slug === slug,
    );
    return libro?.titulo || slug;
  }

  function mensajeDe(accion, slug) {
    const titulo = tituloDe(slug);
    if (accion === "publicar") {
      return `¿Publicar "${titulo}"? Va a quedar visible en el catálogo público.`;
    }
    if (accion === "despublicar") {
      return `¿Despublicar "${titulo}"? Dejará de estar visible en el catálogo público.`;
    }
    return `¿Eliminar "${titulo}"? Se borrarán el libro y todos sus fragmentos. Esta acción no se puede deshacer.`;
  }

  async function ejecutar(accion, slug, { confirmado = false } = {}) {
    if (obtenerEstado().mutando) {
      return { etapa: "ignorado" };
    }

    // La pantalla de publicación ya mostró su propia confirmación con el
    // resumen del libro; en ese caso no se pide una segunda vez.
    if (!confirmado && !confirmar(mensajeDe(accion, slug))) {
      return { etapa: "cancelado" };
    }

    despachar({ tipo: "MUTANDO", accion, slug });

    try {
      const respuesta = await api[accion](slug);
      despachar({
        tipo: "MUTACION_OK",
        accion,
        mensaje: MENSAJES_OK[accion],
      });
      // La fuente de verdad es el servidor: se refresca siempre.
      await recargar();
      return { etapa: "ok", accion, respuesta };
    } catch (error) {
      if (error?.estado === 401) {
        despachar({ tipo: "SESION_EXPIRADA" });
        alVolverAClave();
        return { etapa: "error", codigo: 401 };
      }

      const mensaje = mensajeDeAccion(error);
      despachar({
        tipo: "MUTACION_ERROR",
        mensaje,
        codigo: error?.estado ?? null,
      });
      return { etapa: "error", mensaje };
    }
  }

  return {
    publicar: (slug, opciones) => ejecutar("publicar", slug, opciones),
    despublicar: (slug, opciones) => ejecutar("despublicar", slug, opciones),
    eliminar: (slug, opciones) => ejecutar("eliminar", slug, opciones),
  };
}
