/**
 * backoffice/src/pantallas/PantallaRevision.jsx
 * ─────────────────────────────────────────────
 * T9 — Revisión de un libro (C3): carga `GET /api/admin/libros/{slug}`, lista
 * los fragmentos por `orden` y permite editar título, tags y metadata de cada
 * uno, además de marcarlo como revisado.
 *
 * El texto se muestra siempre como texto plano (nunca como HTML). La pantalla
 * no arma peticiones: delega en `useEditorFragmento` y en la capa de API.
 */
import { useEffect, useState } from "react";

import EditorMetadata from "../componentes/EditorMetadata.jsx";
import EditorTags from "../componentes/EditorTags.jsx";
import { etiquetaRevision } from "../revision/maquinaRevision.js";
import { useEditorFragmento } from "../revision/useEditorFragmento.js";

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

function EtiquetaEstado({ fragmento }) {
  const estado = etiquetaRevision(fragmento);
  return (
    <span>
      <strong>{estado === "revisado" ? "Revisado" : "Sugerido"}</strong>
    </span>
  );
}

function EditorFragmento({ api, fragmento, alGuardado, alCerrar }) {
  const {
    estado,
    editar,
    agregarTag,
    quitarTag,
    cambiarMetadata,
    marcarRevisado,
    guardar,
  } = useEditorFragmento({ api, fragmento });

  const [aviso, setAviso] = useState(null);
  const revisado = estado.actual?.tagueo?.revisado === true;

  async function guardarCambios() {
    setAviso(null);
    const resultado = await guardar();
    if (resultado.etapa === "guardado") {
      alGuardado(resultado.fragmento ?? estado.actual);
      setAviso("Cambios guardados.");
    } else if (resultado.etapa === "sin_cambios") {
      setAviso("No hay cambios para guardar.");
    }
  }

  return (
    <section aria-label={`Editar fragmento ${fragmento.orden}`}>
      <fieldset disabled={estado.guardando}>
        <legend>Editar fragmento {fragmento.orden}</legend>

        <label htmlFor={`titulo-${fragmento.id}`}>Título</label>
        <input
          id={`titulo-${fragmento.id}`}
          type="text"
          value={estado.actual?.titulo ?? ""}
          onChange={(evento) => editar("titulo", evento.target.value)}
        />

        <EditorTags
          tags={estado.actual?.tags ?? []}
          alAgregar={agregarTag}
          alQuitar={quitarTag}
          deshabilitado={estado.guardando}
        />

        <EditorMetadata
          metadata={estado.actual?.metadata ?? {}}
          alCambiar={cambiarMetadata}
          deshabilitado={estado.guardando}
        />

        <p>
          <label>
            <input
              type="checkbox"
              checked={revisado}
              onChange={marcarRevisado}
              disabled={revisado || estado.guardando}
            />{" "}
            Marcar como revisado
          </label>{" "}
          <EtiquetaEstado fragmento={estado.actual} />
        </p>
      </fieldset>

      {estado.error && <p role="alert">{estado.error}</p>}
      {aviso && <p aria-live="polite">{aviso}</p>}

      <div>
        <button
          type="button"
          onClick={guardarCambios}
          disabled={estado.guardando}
        >
          {estado.guardando ? "Guardando…" : "Guardar cambios"}
        </button>
        <button type="button" onClick={alCerrar} disabled={estado.guardando}>
          Cerrar editor
        </button>
      </div>
    </section>
  );
}

export default function PantallaRevision({ api, slug, alVolverAClave }) {
  const [estado, setEstado] = useState({
    etapa: "cargando",
    libro: null,
    fragmentos: [],
    error: null,
  });
  const [activo, setActivo] = useState(null);

  useEffect(() => {
    let vigente = true;

    async function cargar() {
      setEstado((anterior) => ({ ...anterior, etapa: "cargando", error: null }));
      try {
        const detalle = await api.obtenerLibro(slug);
        if (!vigente) return;
        setEstado({
          etapa: "listo",
          libro: detalle?.libro ?? null,
          fragmentos: Array.isArray(detalle?.fragmentos) ? detalle.fragmentos : [],
          error: null,
        });
      } catch (error) {
        if (!vigente) return;
        if (error?.estado === 401) {
          alVolverAClave();
          return;
        }
        setEstado({
          etapa: "error",
          libro: null,
          fragmentos: [],
          error: error?.message ?? "No se pudo cargar el libro.",
        });
      }
    }

    cargar();
    return () => {
      vigente = false;
    };
  }, [api, slug, alVolverAClave]);

  function actualizarFragmento(fragmento) {
    setEstado((anterior) => ({
      ...anterior,
      fragmentos: anterior.fragmentos.map((actual) =>
        actual.id === fragmento.id ? fragmento : actual,
      ),
    }));
  }

  return (
    <section aria-labelledby="revision-titulo">
      <h2 id="revision-titulo">Revisión</h2>

      <p aria-live="polite">
        {estado.etapa === "cargando" && "Cargando libro…"}
        {estado.etapa === "listo" &&
          `${estado.libro?.titulo || slug}: ${estado.fragmentos.length} fragmentos.`}
      </p>

      {estado.etapa === "error" && (
        <div role="alert">
          <p>{estado.error}</p>
        </div>
      )}

      {estado.libro && (
        <section aria-labelledby="datos-libro-titulo">
          <h3 id="datos-libro-titulo">Datos del libro</h3>
          <dl>
            <dt>Título</dt>
            <dd>{estado.libro.titulo || "Sin título"}</dd>
            <dt>Autor</dt>
            <dd>{estado.libro.autor || "Sin autor"}</dd>
            <dt>Año</dt>
            <dd>{estado.libro.anio ?? "Sin año"}</dd>
            <dt>Tipo de fuente</dt>
            <dd>{estado.libro.fuente_tipo || "Sin especificar"}</dd>
            <dt>Estado</dt>
            <dd>{estado.libro.estado === "publicado" ? "Publicado" : "Borrador"}</dd>
            <dt>Slug</dt>
            <dd>
              <code>{estado.libro.slug || slug}</code>
            </dd>
            <dt>Fecha de creación</dt>
            <dd>{formatearFecha(estado.libro.creado)}</dd>
          </dl>
          {estado.libro.resumen && <p>Resumen: {estado.libro.resumen}</p>}
        </section>
      )}

      {estado.etapa === "listo" && estado.fragmentos.length === 0 && (
        <p>Este libro todavía no tiene fragmentos.</p>
      )}

      {estado.fragmentos.length > 0 && (
        <ol>
          {estado.fragmentos.map((fragmento) => (
            <li key={fragmento.id}>
              <article aria-labelledby={`fragmento-${fragmento.id}`}>
                <h3 id={`fragmento-${fragmento.id}`}>
                  {fragmento.orden}. {fragmento.titulo || "Fragmento sin título"}
                </h3>

                <p>
                  {fragmento.seccion ? `Sección: ${fragmento.seccion}. ` : ""}
                  <EtiquetaEstado fragmento={fragmento} />
                </p>

                <p style={{ whiteSpace: "pre-wrap" }}>{fragmento.contenido}</p>

                <p>
                  Tags:{" "}
                  {fragmento.tags?.length
                    ? fragmento.tags.join(", ")
                    : "sin tags"}
                </p>

                {fragmento.metadata && Object.keys(fragmento.metadata).length > 0 && (
                  <div>
                    Metadata:
                    <ul>
                      {Object.entries(fragmento.metadata).map(([clave, valor]) => (
                        <li key={clave}>
                          <code>{clave}</code>:{" "}
                          {typeof valor === "string"
                            ? valor
                            : JSON.stringify(valor)}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {activo === fragmento.id ? (
                  <EditorFragmento
                    api={api}
                    fragmento={fragmento}
                    alGuardado={actualizarFragmento}
                    alCerrar={() => setActivo(null)}
                  />
                ) : (
                  <button type="button" onClick={() => setActivo(fragmento.id)}>
                    Editar fragmento {fragmento.orden}
                  </button>
                )}
              </article>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
