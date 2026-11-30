/**
 * backoffice/src/componentes/TarjetaLibro.jsx
 * ───────────────────────────────────────────
 * T8 — Tarjeta de un libro en la lista admin: título, estado, fecha, slug,
 * cantidad de fragmentos (si se conoce) y acción "Abrir".
 *
 * Las acciones de publicar/despublicar/eliminar llegan en T10 como `acciones`.
 */
function formatearFecha(valor) {
  if (!valor) return "sin fecha";
  const fecha = new Date(valor);
  if (Number.isNaN(fecha.getTime())) return String(valor);
  return fecha.toLocaleDateString("es-AR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  });
}

export default function TarjetaLibro({ libro, alAbrir, abriendo = false, acciones = null }) {
  const titulo = libro?.titulo || libro?.slug || "Libro sin título";

  return (
    <article aria-labelledby={`libro-${libro?.slug}`}>
      <h3 id={`libro-${libro?.slug}`}>{titulo}</h3>

      <p>
        <span>{libro?.estado === "publicado" ? "Publicado" : "Borrador"}</span>
        {" · "}
        <time dateTime={libro?.creado}>{formatearFecha(libro?.creado)}</time>
        {" · "}
        <code>{libro?.slug}</code>
      </p>

      {libro?.autor && <p>Autor: {libro.autor}</p>}
      {typeof libro?.cantidadFragmentos === "number" && (
        <p>{libro.cantidadFragmentos} fragmentos</p>
      )}

      <div>
        <button
          type="button"
          onClick={() => alAbrir(libro.slug)}
          disabled={abriendo}
          aria-label={`Abrir el libro ${titulo}`}
        >
          {abriendo ? "Abriendo…" : "Abrir"}
        </button>
        {acciones}
      </div>
    </article>
  );
}
