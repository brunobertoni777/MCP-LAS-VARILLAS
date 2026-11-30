/**
 * backoffice/src/pantallas/PantallaNuevoLibro.jsx
 * ───────────────────────────────────────────────
 * T7 — Formulario de alta de un libro (C1, C2):
 * metadatos + selector `.txt` → vista previa → iniciar/reanudar con progreso.
 *
 * La pantalla solo lee el archivo (FileReader) y delega todo lo demás en el
 * hook: no llama a `fetch` ni calcula particiones por su cuenta.
 */
import { useRef, useState } from "react";

import BarraProgreso from "../componentes/BarraProgreso.jsx";
import VistaPreviaArchivo from "../componentes/VistaPreviaArchivo.jsx";

const FORMULARIO_VACIO = {
  titulo: "",
  autor: "",
  anio: "",
  fuente_tipo: "primaria",
};

const ETAPAS_OCUPADAS = new Set(["creando", "enviando", "finalizando"]);

export default function PantallaNuevoLibro({
  estado,
  alAnalizar,
  alIniciar,
  alReanudar,
  alOlvidar,
}) {
  const [formulario, setFormulario] = useState(FORMULARIO_VACIO);
  const [errorLectura, setErrorLectura] = useState(null);
  const entradaArchivo = useRef(null);

  const ocupado = ETAPAS_OCUPADAS.has(estado.etapa);
  const puedeEnviar =
    Boolean(estado.archivo) && Boolean(formulario.titulo.trim()) && !ocupado;

  function cambiarCampo(evento) {
    const { name, value } = evento.target;
    setFormulario((anterior) => ({ ...anterior, [name]: value }));
  }

  function elegirArchivo(evento) {
    const archivo = evento.target.files?.[0];
    setErrorLectura(null);
    if (!archivo) return;

    const lector = new FileReader();
    lector.onload = () => {
      alAnalizar({ nombre: archivo.name, texto: String(lector.result ?? "") });
    };
    lector.onerror = () => {
      setErrorLectura("No se pudo leer el archivo. Probá de nuevo.");
    };
    lector.readAsText(archivo, "UTF-8");
  }

  function enviar(evento) {
    evento.preventDefault();
    const metadatos = {
      titulo: formulario.titulo.trim(),
      autor: formulario.autor.trim(),
      anio: Number(formulario.anio),
      fuente_tipo: formulario.fuente_tipo,
    };
    alIniciar(metadatos);
  }

  return (
    <section aria-labelledby="nuevo-libro-titulo">
      <h2 id="nuevo-libro-titulo">Nuevo libro</h2>

      <form onSubmit={enviar}>
        <fieldset disabled={ocupado}>
          <legend>Datos del libro</legend>

          <label htmlFor="titulo">Título</label>
          <input
            id="titulo"
            name="titulo"
            value={formulario.titulo}
            onChange={cambiarCampo}
            required
          />

          <label htmlFor="autor">Autor</label>
          <input
            id="autor"
            name="autor"
            value={formulario.autor}
            onChange={cambiarCampo}
          />

          <label htmlFor="anio">Año</label>
          <input
            id="anio"
            name="anio"
            type="number"
            min={1800}
            max={2100}
            value={formulario.anio}
            onChange={cambiarCampo}
          />

          <label htmlFor="fuente-tipo">Tipo de fuente</label>
          <select
            id="fuente-tipo"
            name="fuente_tipo"
            value={formulario.fuente_tipo}
            onChange={cambiarCampo}
          >
            <option value="primaria">Primaria</option>
            <option value="secundaria">Secundaria</option>
          </select>

          <label htmlFor="archivo">Archivo .txt</label>
          <input
            id="archivo"
            ref={entradaArchivo}
            type="file"
            accept=".txt,text/plain"
            onChange={elegirArchivo}
          />
        </fieldset>

        {errorLectura && <p role="alert">{errorLectura}</p>}

        <VistaPreviaArchivo analisis={estado.archivo} />

        <div>
          <button type="submit" disabled={!puedeEnviar}>
            Iniciar carga
          </button>
          <button
            type="button"
            onClick={() => alReanudar({
              titulo: formulario.titulo.trim(),
              autor: formulario.autor.trim(),
              anio: Number(formulario.anio),
              fuente_tipo: formulario.fuente_tipo,
            })}
            disabled={ocupado || !estado.archivo}
          >
            Reanudar carga guardada
          </button>
          <button
            type="button"
            onClick={() => {
              setFormulario(FORMULARIO_VACIO);
              if (entradaArchivo.current) entradaArchivo.current.value = "";
              alOlvidar();
            }}
            disabled={ocupado}
          >
            Olvidar carga
          </button>
        </div>
      </form>

      {estado.etapa !== "inactivo" && <BarraProgreso estado={estado} />}
    </section>
  );
}
