/**
 * backoffice/src/revision/useEditorFragmento.js
 * ─────────────────────────────────────────────
 * T9 — Conecta la máquina de estados pura del editor (`maquinaRevision`) con
 * React. La pantalla solo pinta `estado` y llama las acciones.
 */
import { useMemo, useReducer, useRef } from "react";

import { crearControladorRevision } from "./controladorRevision.js";
import { aplicarEventoRevision, crearEstadoRevision } from "./maquinaRevision.js";

/**
 * @param {{ api: { actualizarFragmento: Function }, fragmento: object }} opciones
 */
export function useEditorFragmento({ api, fragmento }) {
  const [estado, despachar] = useReducer(
    aplicarEventoRevision,
    fragmento,
    crearEstadoRevision,
  );

  const estadoRef = useRef(estado);
  estadoRef.current = estado;

  const controlador = useMemo(
    () =>
      crearControladorRevision({
        api,
        despachar,
        obtenerEstado: () => estadoRef.current,
      }),
    [api],
  );

  return { estado, ...controlador };
}
