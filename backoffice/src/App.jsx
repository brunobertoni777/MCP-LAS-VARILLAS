/**
 * backoffice/src/App.jsx
 * ──────────────────────
 * Punto de entrada y guardia de clave (T3 + T7). Si no hay clave en
 * sessionStorage, se muestra PantallaClave. Al ingresarla se valida con una
 * petición real (`GET /api/admin/libros`): 401 → "La clave no es válida.".
 * Con clave válida se muestra la pantalla "Nuevo libro". Las pantallas
 * "Libros" y "Revisión" y la navegación llegan en T8/T9.
 */
import { useState } from "react";

import { crearClienteApi } from "./api/cliente.js";
import { useCargaLibro } from "./hooks/useCargaLibro.js";
import PantallaClave from "./pantallas/PantallaClave.jsx";
import PantallaLibros from "./pantallas/PantallaLibros.jsx";
import PantallaNuevoLibro from "./pantallas/PantallaNuevoLibro.jsx";
import { guardarClave, leerClave, olvidarClave } from "./token/proveedorToken.js";

const api = crearClienteApi({ obtenerClave: leerClave });

function Backoffice({ alOlvidarClave }) {
  const [vista, setVista] = useState("libros");
  const [seleccion, setSeleccion] = useState(null);
  const { estado, analizarArchivo, iniciar, reanudar, olvidar } = useCargaLibro({ api });

  function abrirLibro(slug) {
    setSeleccion(slug);
    setVista("revision");
  }

  if (vista === "nuevo") {
    return (
      <>
        <nav aria-label="Navegación principal">
          <button type="button" onClick={() => setVista("libros")}>
            Volver a libros
          </button>
          <button type="button" onClick={alOlvidarClave}>
            Olvidar clave
          </button>
        </nav>
        <PantallaNuevoLibro
          estado={estado}
          alAnalizar={analizarArchivo}
          alIniciar={iniciar}
          alReanudar={reanudar}
          alOlvidar={olvidar}
        />
      </>
    );
  }

  if (vista === "revision") {
    return (
      <>
        <nav aria-label="Navegación principal">
          <button type="button" onClick={() => setVista("libros")}>
            Volver a libros
          </button>
          <button type="button" onClick={alOlvidarClave}>
            Olvidar clave
          </button>
        </nav>
        <section aria-labelledby="revision-titulo">
          <h2 id="revision-titulo">Revisión</h2>
          <p>
            Libro <code>{seleccion}</code>. Pantalla de edición pendiente (T9).
          </p>
        </section>
      </>
    );
  }

  return (
    <>
      <nav aria-label="Navegación principal">
        <button type="button" onClick={() => setVista("libros")} aria-current="page">
          Libros
        </button>
        <button type="button" onClick={alOlvidarClave}>
          Olvidar clave
        </button>
      </nav>
      <PantallaLibros
        api={api}
        alAbrirLibro={abrirLibro}
        alVolverAClave={alOlvidarClave}
        alNuevoLibro={() => setVista("nuevo")}
      />
    </>
  );
}

export default function App() {
  const [clave, setClave] = useState(() => leerClave());
  const [errorClave, setErrorClave] = useState(null);
  const [verificando, setVerificando] = useState(false);

  async function ingresar(valor) {
    if (!guardarClave(valor)) return;

    setVerificando(true);
    setErrorClave(null);

    try {
      await api.listarLibros();
      setClave(leerClave());
    } catch (error) {
      if (error.estado === 401) {
        olvidarClave();
        setErrorClave("La clave no es válida.");
      } else {
        setErrorClave(error.message);
      }
    } finally {
      setVerificando(false);
    }
  }

  if (!clave) {
    return (
      <PantallaClave
        onIngresar={ingresar}
        mensajeError={errorClave}
        deshabilitado={verificando}
      />
    );
  }

  return (
    <main>
      <h1>Backoffice — Las Varillas</h1>
      <Backoffice
        alOlvidarClave={() => {
          olvidarClave();
          setClave(null);
          setErrorClave(null);
        }}
      />
    </main>
  );
}
