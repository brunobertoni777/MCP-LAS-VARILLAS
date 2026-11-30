/**
 * backoffice/src/componentes/EditorTags.jsx
 * ─────────────────────────────────────────
 * T9 — Editor de tags de un fragmento (C3): agrega y quita chips. No guarda
 * contra la API; solo informa los cambios al controlador de la pantalla.
 */
import { useId, useState } from "react";

export default function EditorTags({
  tags = [],
  alAgregar,
  alQuitar,
  deshabilitado = false,
}) {
  const [nuevo, setNuevo] = useState("");
  const idEntrada = useId();

  function agregar(evento) {
    evento.preventDefault();
    const tag = nuevo.trim();
    if (!tag) return;
    alAgregar(tag);
    setNuevo("");
  }

  return (
    <section aria-label="Tags del fragmento">
      <h4>Tags</h4>

      {tags.length === 0 ? (
        <p>Sin tags.</p>
      ) : (
        <ul>
          {tags.map((tag) => (
            <li key={tag}>
              <span>{tag}</span>{" "}
              <button
                type="button"
                onClick={() => alQuitar(tag)}
                disabled={deshabilitado}
                aria-label={`Quitar el tag ${tag}`}
              >
                Quitar
              </button>
            </li>
          ))}
        </ul>
      )}

      <label htmlFor={idEntrada}>Agregar tag</label>
      <input
        id={idEntrada}
        type="text"
        value={nuevo}
        onChange={(evento) => setNuevo(evento.target.value)}
        onKeyDown={(evento) => {
          if (evento.key === "Enter") agregar(evento);
        }}
        disabled={deshabilitado}
        placeholder="historia"
      />
      <button
        type="button"
        onClick={agregar}
        disabled={deshabilitado || !nuevo.trim()}
      >
        Agregar
      </button>
    </section>
  );
}
