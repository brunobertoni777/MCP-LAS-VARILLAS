/**
 * backoffice/src/componentes/EditorMetadata.jsx
 * ─────────────────────────────────────────────
 * T9 — Editor de pares clave/valor de `metadata` (C3). El valor acepta texto
 * o JSON; si el JSON es inválido se guarda como texto. Una clave repetida se
 * marca como error y no se envía a la pantalla hasta corregirla.
 */
import { useId, useState } from "react";

import { metadataAPares, paresAMetadata } from "../revision/metadata.js";

export default function EditorMetadata({
  metadata = {},
  alCambiar,
  deshabilitado = false,
}) {
  const [pares, setPares] = useState(() => metadataAPares(metadata));
  const [error, setError] = useState(null);
  const idBase = useId();

  function actualizar(siguientes) {
    setPares(siguientes);
    try {
      const objeto = paresAMetadata(siguientes);
      setError(null);
      alCambiar(objeto);
    } catch (fallo) {
      setError(fallo.message);
    }
  }

  function cambiarPar(indice, campo, valor) {
    actualizar(
      pares.map((par, posicion) =>
        posicion === indice ? { ...par, [campo]: valor } : par,
      ),
    );
  }

  function quitarPar(indice) {
    actualizar(pares.filter((_, posicion) => posicion !== indice));
  }

  return (
    <section aria-label="Metadata del fragmento">
      <h4>Metadata</h4>

      {pares.length === 0 ? (
        <p>Sin metadata.</p>
      ) : (
        <ul>
          {pares.map((par, indice) => {
            const idClave = `${idBase}-clave-${indice}`;
            const idValor = `${idBase}-valor-${indice}`;
            return (
              <li key={`${idBase}-${indice}`}>
                <label htmlFor={idClave}>Clave</label>
                <input
                  id={idClave}
                  type="text"
                  value={par.clave}
                  onChange={(evento) =>
                    cambiarPar(indice, "clave", evento.target.value)
                  }
                  disabled={deshabilitado}
                />

                <label htmlFor={idValor}>Valor (texto o JSON)</label>
                <input
                  id={idValor}
                  type="text"
                  value={par.valor}
                  onChange={(evento) =>
                    cambiarPar(indice, "valor", evento.target.value)
                  }
                  disabled={deshabilitado}
                />

                <button
                  type="button"
                  onClick={() => quitarPar(indice)}
                  disabled={deshabilitado}
                  aria-label={`Quitar la clave ${par.clave || "vacía"}`}
                >
                  Quitar
                </button>
              </li>
            );
          })}
        </ul>
      )}

      <button
        type="button"
        onClick={() => actualizar([...pares, { clave: "", valor: "" }])}
        disabled={deshabilitado}
      >
        Agregar par
      </button>

      {error && <p role="alert">{error}</p>}
    </section>
  );
}
