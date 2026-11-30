/**
 * backoffice/src/revision/controladorRevision.js
 * ──────────────────────────────────────────────
 * T9 — Acciones del editor de fragmentos (sin React). La pantalla solo llama
 * estas funciones y pinta el estado; acá vive el armado y envío del PATCH.
 */

import { construirPatch } from "./maquinaRevision.js";

/**
 * @param {{
 *   api: { actualizarFragmento: Function },
 *   despachar: (evento: { tipo: string, [clave: string]: unknown }) => void,
 *   obtenerEstado: () => ReturnType<typeof aplicarEventoRevision>,
 * }} opciones
 */
export function crearControladorRevision({ api, despachar, obtenerEstado }) {
  function editar(campo, valor) {
    despachar({ tipo: "CAMBIAR_CAMPO", campo, valor });
  }

  function agregarTag(tag) {
    despachar({ tipo: "AGREGAR_TAG", tag });
  }

  function quitarTag(tag) {
    despachar({ tipo: "QUITAR_TAG", tag });
  }

  function cambiarMetadata(metadata) {
    despachar({ tipo: "CAMBIAR_METADATA", metadata });
  }

  function marcarRevisado() {
    despachar({ tipo: "MARCAR_REVISADO" });
  }

  async function guardar() {
    // Un guardado en curso no se puede solapar con otro.
    if (obtenerEstado().guardando) return { etapa: "ignorado" };

    const estado = obtenerEstado();
    const patch = construirPatch(estado.original, estado.actual);
    if (Object.keys(patch).length === 0) return { etapa: "sin_cambios" };

    despachar({ tipo: "GUARDANDO" });
    try {
      const respuesta = await api.actualizarFragmento(estado.actual.id, patch);
      // La API responde { fragmento, version }; si faltara el fragmento,
      // se usa el actual con el patch aplicado.
      const fragmento = respuesta?.fragmento ?? { ...estado.actual, ...patch };
      despachar({
        tipo: "GUARDADO",
        fragmento,
        version: respuesta?.version,
      });
      return {
        etapa: "guardado",
        version: respuesta?.version,
        fragmento,
      };
    } catch (error) {
      const mensaje = error?.message ?? "Ocurrió un error inesperado.";
      despachar({ tipo: "ERROR_GUARDADO", mensaje });
      return { etapa: "error", mensaje };
    }
  }

  return { editar, agregarTag, quitarTag, cambiarMetadata, marcarRevisado, guardar };
}
