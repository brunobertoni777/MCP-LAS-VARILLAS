/**
 * backoffice/src/pantallas/PantallaLibros.jsx
 * ───────────────────────────────────────────
 * T8 — Listado admin de libros (borradores y publicados). Estados de carga,
 * error y vacío; abre un libro y navega a "Revisión". No llama a `fetch`.
 */
import TarjetaLibro from "../componentes/TarjetaLibro.jsx";
import { useLibros } from "../libros/controladorLibros.js";

export default function PantallaLibros({ api, alAbrirLibro, alVolverAClave, alNuevoLibro }) {
  const { estado, cargar, abrir } = useLibros({ api, alAbrirLibro, alVolverAClave });

  return (
    <section aria-labelledby="libros-titulo">
      <header>
        <h2 id="libros-titulo">Libros</h2>
        <button type="button" onClick={alNuevoLibro}>
          Nuevo libro
        </button>
        <button type="button" onClick={() => cargar()} disabled={estado.etapa === "cargando"}>
          Recargar
        </button>
      </header>

      <p aria-live="polite">
        {estado.etapa === "cargando" && "Cargando libros…"}
        {estado.etapa === "listo" && `${estado.libros.length} libros.`}
        {estado.etapa === "vacio" && "Todavía no hay libros cargados."}
      </p>

      {estado.etapa === "error" && (
        <div role="alert">
          <p>{estado.error}</p>
          <button type="button" onClick={() => cargar()}>
            Reintentar
          </button>
        </div>
      )}

      {estado.etapa === "vacio" && (
        <p>
          Creá el primero con el botón <strong>Nuevo libro</strong>.
        </p>
      )}

      {estado.libros.length > 0 && (
        <ul>
          {estado.libros.map((libro) => (
            <li key={libro.slug}>
              <TarjetaLibro
                libro={libro}
                alAbrir={abrir}
                abriendo={estado.abriendo === libro.slug}
              />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
