/**
 * backoffice/src/revision/maquinaRevision.js
 * ──────────────────────────────────────────
 * T9 — Estado puro del editor de fragmentos (criterio C3).
 *
 * Sin React, sin red y sin DOM: recibe el fragmento, los eventos del editor y
 * devuelve el estado siguiente sin mutar. El PATCH se arma comparando el
 * fragmento original contra el editado, para enviar solo lo que cambió.
 */

/**
 * Copia profunda de un fragmento (solo datos planos de la API).
 * @template T
 * @param {T} valor
 * @returns {T}
 */
function clonar(valor) {
  return valor === undefined ? valor : JSON.parse(JSON.stringify(valor));
}

/**
 * Comparación profunda de valores planos (objetos, arrays y primitivos).
 * @param {unknown} a
 * @param {unknown} b
 * @returns {boolean}
 */
function sonIguales(a, b) {
  if (a === b) return true;
  if (Array.isArray(a) || Array.isArray(b)) {
    if (!Array.isArray(a) || !Array.isArray(b) || a.length !== b.length) {
      return false;
    }
    return a.every((valor, indice) => sonIguales(valor, b[indice]));
  }
  if (a && b && typeof a === "object" && typeof b === "object") {
    const clavesA = Object.keys(a);
    const clavesB = Object.keys(b);
    if (clavesA.length !== clavesB.length) return false;
    return clavesA.every(
      (clave) => Object.hasOwn(b, clave) && sonIguales(a[clave], b[clave]),
    );
  }
  return false;
}

/**
 * Estado inicial del editor a partir del fragmento recibido.
 * @param {object} fragmento
 */
export function crearEstadoRevision(fragmento) {
  return {
    original: clonar(fragmento),
    actual: clonar(fragmento),
    version: fragmento?.version ?? null,
    guardando: false,
    error: null,
  };
}

/**
 * Arma el cuerpo del PATCH con los campos realmente modificados.
 * `metadata` se envía completo cuando cambia y `tagueo` solo con `revisado`.
 * @param {object} original
 * @param {object} actual
 * @returns {{ [campo: string]: unknown }}
 */
export function construirPatch(original, actual) {
  const patch = {};

  if (!sonIguales(original?.titulo, actual?.titulo)) {
    patch.titulo = actual?.titulo;
  }
  if (!sonIguales(original?.contenido, actual?.contenido)) {
    patch.contenido = actual?.contenido;
  }
  if (!sonIguales(original?.tags, actual?.tags)) {
    patch.tags = [...(actual?.tags ?? [])];
  }
  if (!sonIguales(original?.metadata, actual?.metadata)) {
    patch.metadata = clonar(actual?.metadata ?? {});
  }
  if (!sonIguales(original?.tagueo?.revisado, actual?.tagueo?.revisado)) {
    patch.tagueo = { revisado: actual?.tagueo?.revisado === true };
  }

  return patch;
}

/**
 * Etiqueta visible del estado de revisión de un fragmento.
 * @param {{ tagueo?: { revisado?: boolean } }} fragmento
 * @returns {"sugerido" | "revisado"}
 */
export function etiquetaRevision(fragmento) {
  return fragmento?.tagueo?.revisado === true ? "revisado" : "sugerido";
}

/**
 * Interpreta un valor escrito como JSON; si no es JSON válido, lo devuelve
 * como texto tal cual.
 * @param {string} valor
 * @returns {unknown}
 */
export function parsearValorJson(valor) {
  try {
    return JSON.parse(valor);
  } catch {
    return valor;
  }
}

/**
 * Reductor del editor de fragmentos.
 * @param {ReturnType<typeof crearEstadoRevision>} estado
 * @param {{ tipo: string, [clave: string]: unknown }} evento
 */
export function aplicarEventoRevision(estado, evento) {
  switch (evento?.tipo) {
    case "CAMBIAR_CAMPO":
      return {
        ...estado,
        actual: { ...estado.actual, [evento.campo]: evento.valor },
        error: null,
      };

    case "AGREGAR_TAG": {
      const tag = String(evento.tag ?? "").trim();
      const tags = estado.actual?.tags ?? [];
      if (!tag || tags.includes(tag)) return estado;
      return {
        ...estado,
        actual: { ...estado.actual, tags: [...tags, tag] },
        error: null,
      };
    }

    case "QUITAR_TAG": {
      const tags = estado.actual?.tags ?? [];
      if (!tags.includes(evento.tag)) return estado;
      return {
        ...estado,
        actual: {
          ...estado.actual,
          tags: tags.filter((tag) => tag !== evento.tag),
        },
        error: null,
      };
    }

    case "CAMBIAR_METADATA":
      return {
        ...estado,
        actual: { ...estado.actual, metadata: clonar(evento.metadata ?? {}) },
        error: null,
      };

    case "MARCAR_REVISADO":
      return {
        ...estado,
        actual: {
          ...estado.actual,
          tagueo: { ...(estado.actual?.tagueo ?? {}), revisado: true },
        },
        error: null,
      };

    case "GUARDANDO":
      return { ...estado, guardando: true, error: null };

    case "GUARDADO": {
      const original = clonar(evento.fragmento);
      return {
        ...estado,
        original,
        actual: clonar(original),
        version: evento.version ?? estado.version,
        guardando: false,
        error: null,
      };
    }

    case "ERROR_GUARDADO":
      return {
        ...estado,
        guardando: false,
        error: evento.mensaje ?? "Ocurrió un error inesperado.",
      };

    default:
      return estado;
  }
}
