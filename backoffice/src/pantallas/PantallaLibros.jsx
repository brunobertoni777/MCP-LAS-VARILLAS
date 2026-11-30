/**
 * backoffice/src/pantallas/PantallaLibros.jsx
 * ───────────────────────────────────────────
 * T8 + T10 — Listado admin de libros (borradores y publicados). Estados de
 * carga, error y vacío; abre un libro y navega a "Revisión"; publica,
 * despublica o elimina con confirmación explícita.
 *
 * La pantalla no llama a `fetch`: solo pinta estado y llama las acciones del
 * hook `useLibros`. Las confirmaciones de publicar se muestran en
 * `PantallaPublicar`; despublicar y eliminar usan la confirmación inyectada.
 */
import { useState } from "react";

import PantallaPublicar from "./PantallaPublicar.jsx";
import TarjetaLibro from "../componentes/TarjetaLibro.jsx";
import { useLibros } from "../libros/controladorLibros.js";

export default function PantallaLibros({
  api,
  alAbrirLibro,
  alVolverAClave,
  alNuevoLibro,
  confirmar,
}) {
  const { estado, cargar, abrir, acciones } = useLibros({
    api,
    alAbrirLibro,
    alVolverAClave,
    confirmar,
  });
  const [aPublicar, setAPublicar] = useState(null);

  const ocupado = Boolean(estado.mutando);

  async function confirmarPublicacion() {
    if (!aPublicar) return;
    const resultado = await acciones.publicar(aPublicar.slug, {
      confirmado: true,
    });
    // Si falló, el panel queda abierto con el motivo visible.
    if (resultado.etapa !== "error") setAPublicar(null);
  }

  return (
    <section aria-labelledby="libros-titulo">
      <header>
        <h2 id="libros-titulo">Libros</h2>
        <button type="button" onClick={alNuevoLibro}>
          Nuevo libro
        </button>
        <button
          type="button"
          onClick={() => cargar()}
          disabled={estado.etapa === "cargando" || ocupado}
        >
          Recargar
        </button>
      </header>

      <p aria-live="polite">
        {estado.etapa === "cargando" && "Cargando libros…"}
        {estado.etapa === "listo" && `${estado.libros.length} libros.`}
        {estado.etapa === "vacio" && "Todavía no hay libros cargados."}
        {estado.aviso && ` ${estado.aviso}`}
      </p>

      {estado.etapa === "error" && (
        <div role="alert">
          <p>{estado.error}</p>
          <button type="button" onClick={() => cargar()}>
            Reintentar
          </button>
        </div>
      )}

      {estado.errorAccion && (
        <p role="alert">
          No se pudo completar la operación: {estado.errorAccion}
        </p>
      )}

      {estado.etapa === "vacio" && (
        <p>
          Creá el primero con el botón <strong>Nuevo libro</strong>.
        </p>
      )}

      {aPublicar && (
        <PantallaPublicar
          libro={aPublicar}
          ocupado={ocupado}
          error={estado.errorAccion}
          alConfirmar={confirmarPublicacion}
          alCancelar={() => setAPublicar(null)}
        />
      )}

      {estado.libros.length > 0 && (
        <ul>
          {estado.libros.map((libro) => (
            <li key={libro.slug}>
              <TarjetaLibro
                libro={libro}
                alAbrir={abrir}
                abriendo={estado.abriendo === libro.slug}
                acciones={
                  <>
                    {libro.estado === "publicado" ? (
                      <button
                        type="button"
                        onClick={() => acciones.despublicar(libro.slug)}
                        disabled={ocupado}
                        aria-label={`Despublicar el libro ${libro.titulo || libro.slug}`}
                      >
                        Despublicar
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={() => setAPublicar(libro)}
                        disabled={ocupado}
                        aria-label={`Publicar el libro ${libro.titulo || libro.slug}`}
                      >
                        Publicar
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => acciones.eliminar(libro.slug)}
                      disabled={ocupado}
                      aria-label={`Eliminar el libro ${libro.titulo || libro.slug}`}
                    >
                      Eliminar
                    </button>
                  </>
                }
              />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
