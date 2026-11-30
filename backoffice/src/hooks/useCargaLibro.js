/**
 * backoffice/src/hooks/useCargaLibro.js
 * ─────────────────────────────────────
 * T7 — Une el reducer (T5), el orquestador (T6) y el análisis del archivo (T4)
 * con React.
 *
 * La lógica vive en `crearControladorCarga`, una fábrica sin React ni DOM para
 * poder probarla con `node --test`. El hook solo la conecta a `useReducer`.
 */

import { useMemo, useReducer, useRef } from "react";

import {
  guardarCargaEnSesion,
  leerCargaDeSesion,
  olvidarCargaDeSesion,
} from "../carga/almacenCarga.js";
import { analizarArchivo } from "../carga/archivo.js";
import { ejecutarCarga } from "../carga/ejecutarCarga.js";
import { estadoInicial, reductorCarga } from "../carga/maquinaCarga.js";

const ETAPAS_EN_CURSO = new Set(["creando", "enviando", "finalizando"]);

/**
 * @param {{
 *   api: ReturnType<typeof import("../api/cliente.js").crearClienteApi>,
 *   despachar: (evento: { tipo: string, [clave: string]: unknown }) => void,
 *   obtenerEtapa: () => string,
 *   analizar?: typeof analizarArchivo,
 *   ejecutar?: typeof ejecutarCarga,
 *   guardarCarga?: (carga: { carga_id: string, slug: string }) => void,
 *   leerCarga?: () => ({ carga_id: string, slug: string } | null),
 *   olvidarCarga?: () => void,
 *   dividir?: (texto: string, limite: number) => string[],
 *   calcularHash?: (texto: string) => Promise<string>,
 *   esperar?: (ms: number) => Promise<void>,
 * }} opciones
 */
export function crearControladorCarga({
  api,
  despachar,
  obtenerEtapa = () => "inactivo",
  analizar = analizarArchivo,
  ejecutar = ejecutarCarga,
  guardarCarga = guardarCargaEnSesion,
  leerCarga = leerCargaDeSesion,
  olvidarCarga = olvidarCargaDeSesion,
  dividir,
  calcularHash,
  esperar,
}) {
  // El archivo elegido se conserva fuera del estado de React para no re-renderizar
  // en cada tecla; el estado sí guarda su resumen (nombre, tamaño, partes).
  let archivoActual = null;

  function registrarAnalisis({ nombre, texto }) {
    try {
      const analisis = analizar({ nombre, texto });
      archivoActual = { ...analisis, texto };
      despachar({ tipo: "ARCHIVO_ANALIZADO", archivo: archivoActual });
      return analisis;
    } catch (error) {
      despachar({
        tipo: "ERROR",
        mensaje: error?.message ?? "No se pudo leer el archivo.",
      });
      return null;
    }
  }

  async function correr(metadatos, libroPrevio = null) {
    const resultado = await ejecutar({
      api,
      texto: archivoActual.texto,
      metadatos,
      libro: libroPrevio ?? undefined,
      dividir,
      calcularHash,
      esperar,
      alCrearLibro: (libro) => {
        despachar({
          tipo: "LIBRO_CREADO",
          libro: { slug: libro.slug, cargaId: libro.carga_id },
        });
        guardarCarga({ carga_id: libro.carga_id, slug: libro.slug });
      },
      alProgreso: (progreso) => {
        for (const numero of progreso.partesRecibidas ?? []) {
          despachar({ tipo: "PARTE_ENVIADA", parte: numero });
        }
        if (progreso.parte != null) {
          despachar({ tipo: "PARTE_ENVIADA", parte: progreso.parte });
        }
      },
    });

    if (resultado.etapa === "completado") {
      despachar({ tipo: "FINALIZANDO" });
      despachar({ tipo: "COMPLETADO", resultado: resultado.resultado });
      olvidarCarga();
    } else if (resultado.etapa === "pausado") {
      despachar({ tipo: "ENVIO_PAUSADO", mensaje: resultado.mensaje });
    } else {
      despachar({ tipo: "ERROR", mensaje: resultado.mensaje });
    }

    return resultado;
  }

  return {
    analizarArchivo: registrarAnalisis,

    async iniciar(metadatos) {
      if (ETAPAS_EN_CURSO.has(obtenerEtapa())) {
        return { etapa: "ignorado" };
      }
      if (!archivoActual) {
        despachar({
          tipo: "ERROR",
          mensaje: "Elegí un archivo .txt antes de iniciar la carga.",
        });
        return { etapa: "error", mensaje: "Falta el archivo." };
      }

      despachar({ tipo: "INICIAR" });
      return correr(metadatos);
    },

    async reanudar(metadatos) {
      if (ETAPAS_EN_CURSO.has(obtenerEtapa())) {
        return { etapa: "ignorado" };
      }

      const guardada = leerCarga();
      if (!guardada?.carga_id) {
        despachar({
          tipo: "ERROR",
          mensaje: "No hay una carga guardada para reanudar.",
        });
        return { etapa: "error", mensaje: "No hay carga guardada." };
      }
      if (!archivoActual) {
        despachar({
          tipo: "ERROR",
          mensaje: "Elegí el mismo archivo .txt para reanudar la carga.",
        });
        return { etapa: "error", mensaje: "Falta el archivo." };
      }

      despachar({ tipo: "INICIAR" });
      despachar({
        tipo: "LIBRO_CREADO",
        libro: { slug: guardada.slug, cargaId: guardada.carga_id },
      });

      return correr(metadatos, {
        libro_id: guardada.libro_id ?? "",
        slug: guardada.slug,
        carga_id: guardada.carga_id,
      });
    },

    olvidar() {
      archivoActual = null;
      olvidarCarga();
      despachar({ tipo: "REINICIAR" });
    },
  };
}

/**
 * Hook de la pantalla "Nuevo libro".
 * @param {{ api: ReturnType<typeof import("../api/cliente.js").crearClienteApi> }} opciones
 */
export function useCargaLibro({ api }) {
  const [estado, despachar] = useReducer(reductorCarga, estadoInicial);
  const estadoRef = useRef(estado);
  estadoRef.current = estado;

  const controlador = useMemo(
    () =>
      crearControladorCarga({
        api,
        despachar,
        obtenerEtapa: () => estadoRef.current.etapa,
      }),
    [api],
  );

  return { estado, ...controlador };
}
