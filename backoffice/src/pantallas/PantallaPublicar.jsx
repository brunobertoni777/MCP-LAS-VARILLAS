/**
 * backoffice/src/pantallas/PantallaPublicar.jsx
 * ─────────────────────────────────────────────
 * T10 — Confirmación de publicación (C4). Muestra el resumen del libro en modo
 * lectura y pide confirmación explícita antes de publicar.
 *
 * Limitación documentada: la spec 03 no expone un endpoint para editar un
 * libro ya creado, así que el resumen no se puede modificar desde acá. Se
 * muestra el que se cargó al crear el libro.
 */

function textoO(valor, respaldo) {
  return valor === null || valor === undefined || valor === "" ? respaldo : valor;
}

export default function PantallaPublicar({
  libro,
  ocupado = false,
  error = null,
  alConfirmar,
  alCancelar,
}) {
  const titulo = textoO(libro?.titulo, libro?.slug || "Libro sin título");

  return (
    <section aria-labelledby="publicar-titulo">
      <h3 id="publicar-titulo">Publicar «{titulo}»</h3>

      <dl>
        <dt>Título</dt>
        <dd>{titulo}</dd>
        <dt>Autor</dt>
        <dd>{textoO(libro?.autor, "Sin autor")}</dd>
        <dt>Año</dt>
        <dd>{textoO(libro?.anio, "Sin año")}</dd>
        <dt>Tipo de fuente</dt>
        <dd>{textoO(libro?.fuente_tipo, "Sin especificar")}</dd>
        <dt>Slug</dt>
        <dd>
          <code>{textoO(libro?.slug, "sin slug")}</code>
        </dd>
        <dt>Resumen</dt>
        <dd>{textoO(libro?.resumen, "Sin resumen cargado.")}</dd>
      </dl>

      <p>
        Al confirmar, el libro pasa a <strong>publicado</strong> y queda visible
        en el catálogo público con todos sus fragmentos.
      </p>
      <p>
        <small>
          El resumen no se puede editar después de crear el libro: el backend
          todavía no expone un endpoint para modificarlo.
        </small>
      </p>

      {error && <p role="alert">{error}</p>}

      <div>
        <button type="button" onClick={alConfirmar} disabled={ocupado}>
          {ocupado ? "Publicando…" : "Confirmar publicación"}
        </button>
        <button type="button" onClick={alCancelar} disabled={ocupado}>
          Cancelar
        </button>
      </div>
    </section>
  );
}
