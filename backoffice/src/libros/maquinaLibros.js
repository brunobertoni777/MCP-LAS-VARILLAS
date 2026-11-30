/**
 * backoffice/src/libros/maquinaLibros.js
 * ──────────────────────────────────────
 * T8 — Estado puro del listado de libros (base de C3 y C4).
 *
 * Separa "lista" (etapa) de "detalle" (`seleccion`), para no perder el listado
 * mientras se abre un libro. Sin React, sin red y sin DOM.
 */

export const estadoInicialLibros = {
  etapa: "inactivo", // inactivo | cargando | listo | vacio | error | abriendo
  libros: [],
  error: null,
  codigo: null,
  abriendo: null, // slug que se está abriendo (evita el doble clic)
  seleccion: null, // { slug, libro, fragmentos, cantidadFragmentos }
  mutando: null, // { accion, slug } mientras hay una mutación en curso
  errorAccion: null, // error de publicar/despublicar/eliminar (no borra la lista)
  codigoAccion: null,
  aviso: null, // confirmación visible de la última mutación exitosa
};

/**
 * @param {typeof estadoInicialLibros} estado
 * @param {{ tipo: string, [clave: string]: unknown }} evento
 */
export function reductorLibros(estado, evento) {
  switch (evento?.tipo) {
    case "REINICIAR":
      return { ...estadoInicialLibros };

    case "CARGANDO":
      return { ...estado, etapa: "cargando", error: null, codigo: null };

    case "LISTA_CARGADA": {
      const libros = Array.isArray(evento.libros) ? evento.libros : [];
      return {
        ...estado,
        etapa: libros.length ? "listo" : "vacio",
        libros,
        error: null,
        codigo: null,
        abriendo: null,
      };
    }

    case "ERROR":
      return {
        ...estado,
        etapa: "error",
        error: evento.mensaje ?? "Ocurrió un error inesperado.",
        codigo: evento.codigo ?? null,
        abriendo: null,
      };

    case "SESION_EXPIRADA":
      return {
        ...estado,
        etapa: "error",
        error: "La clave de administrador no es válida o venció.",
        codigo: 401,
        abriendo: null,
      };

    case "ABRIENDO":
      return { ...estado, abriendo: evento.slug, error: null, codigo: null };

    case "LIBRO_ABIERTO": {
      const fragmentos = Array.isArray(evento.fragmentos) ? evento.fragmentos : [];
      return {
        ...estado,
        abriendo: null,
        seleccion: {
          slug: evento.slug,
          libro: evento.libro ?? null,
          fragmentos,
          cantidadFragmentos: fragmentos.length,
        },
      };
    }

    case "MUTANDO":
      return {
        ...estado,
        mutando: { accion: evento.accion, slug: evento.slug },
        errorAccion: null,
        codigoAccion: null,
        aviso: null,
      };

    case "MUTACION_OK":
      return {
        ...estado,
        mutando: null,
        errorAccion: null,
        codigoAccion: null,
        aviso: evento.mensaje ?? "La operación se completó.",
      };

    case "MUTACION_ERROR":
      return {
        ...estado,
        mutando: null,
        errorAccion: evento.mensaje ?? "Ocurrió un error inesperado.",
        codigoAccion: evento.codigo ?? null,
        aviso: null,
      };

    default:
      return estado;
  }
}
