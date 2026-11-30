/**
 * backoffice/src/libros/controladorLibros.js
 * ──────────────────────────────────────────
 * T8 — Fábrica de acciones del listado de libros (sin React) y hook que la
 * conecta a `useReducer`. La pantalla solo pinta estado y llama acciones.
 */

import { useEffect, useMemo, useReducer, useRef } from "react";

import { estadoInicialLibros, reductorLibros } from "./maquinaLibros.js";
import { crearAccionesLibro } from "./accionesLibro.js";

/**
 * @param {{
 *   api: { listarLibros: Function, obtenerLibro: Function },
 *   despachar: (evento: { tipo: string, [clave: string]: unknown }) => void,
 *   obtenerEstado?: () => typeof estadoInicialLibros,
 *   alVolverAClave?: () => void,
 *   alAbrirLibro?: (slug: string) => void,
 * }} opciones
 */
export function crearControladorLibros({
  api,
  despachar,
  obtenerEstado = () => estadoInicialLibros,
  alVolverAClave = () => {},
  alAbrirLibro = () => {},
}) {
  // Guarda local para que dos clics seguidos no disparen dos peticiones aunque
  // React todavía no haya re-renderizado el estado.
  let abriendoSlug = null;

  async function cargar() {
    const etapa = obtenerEstado().etapa;
    if (etapa === "cargando") return { etapa: "ignorado" };

    despachar({ tipo: "CARGANDO" });
    try {
      const libros = await api.listarLibros();
      despachar({ tipo: "LISTA_CARGADA", libros });
      return { etapa: "listo", libros };
    } catch (error) {
      if (error?.estado === 401) {
        despachar({ tipo: "SESION_EXPIRADA" });
        alVolverAClave();
        return { etapa: "error", codigo: 401 };
      }

      despachar({ tipo: "ERROR", mensaje: error?.message, codigo: error?.estado });
      return { etapa: "error", mensaje: error?.message };
    }
  }

  async function abrir(slug) {
    // Doble clic: si ya se está abriendo ese mismo libro, no se repite.
    if (abriendoSlug === slug || obtenerEstado().abriendo === slug) {
      return { etapa: "ignorado" };
    }

    abriendoSlug = slug;
    despachar({ tipo: "ABRIENDO", slug });

    try {
      const detalle = await api.obtenerLibro(slug);
      const fragmentos = detalle?.fragmentos ?? [];
      despachar({
        tipo: "LIBRO_ABIERTO",
        slug,
        libro: detalle?.libro ?? null,
        fragmentos,
      });
      alAbrirLibro(slug);
      return { etapa: "abierto", slug, cantidadFragmentos: fragmentos.length };
    } catch (error) {
      if (error?.estado === 401) {
        despachar({ tipo: "SESION_EXPIRADA" });
        alVolverAClave();
        return { etapa: "error", codigo: 401 };
      }

      despachar({ tipo: "ERROR", mensaje: error?.message, codigo: error?.estado });
      return { etapa: "error", mensaje: error?.message };
    } finally {
      abriendoSlug = null;
    }
  }

  return { cargar, abrir };
}

/**
 * Hook de la pantalla "Libros". Carga la lista al entrar.
 * @param {{
 *   api: { listarLibros: Function, obtenerLibro: Function },
 *   alVolverAClave?: () => void,
 *   alAbrirLibro?: (slug: string) => void,
 * }} opciones
 */
export function useLibros({ api, alVolverAClave, alAbrirLibro, confirmar }) {
  const [estado, despachar] = useReducer(reductorLibros, estadoInicialLibros);
  const estadoRef = useRef(estado);
  estadoRef.current = estado;

  const controlador = useMemo(
    () =>
      crearControladorLibros({
        api,
        despachar,
        obtenerEstado: () => estadoRef.current,
        alVolverAClave,
        alAbrirLibro,
      }),
    [api, alVolverAClave, alAbrirLibro],
  );

  const acciones = useMemo(
    () =>
      crearAccionesLibro({
        api,
        despachar,
        obtenerEstado: () => estadoRef.current,
        recargar: () => controlador.cargar(),
        alVolverAClave,
        confirmar,
      }),
    [api, controlador, alVolverAClave, confirmar],
  );

  useEffect(() => {
    controlador.cargar();
    // Solo al montar: recargar es una acción explícita del operador.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [controlador]);

  return { estado, ...controlador, acciones };
}
