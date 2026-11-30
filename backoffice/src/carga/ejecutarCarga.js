/**
 * backoffice/src/carga/ejecutarCarga.js
 * ─────────────────────────────────────
 * T6 — Orquestador de la carga (criterio C2).
 *
 * Une la división del texto, la creación del libro borrador, el envío de las
 * partes con reintento, el hash del texto completo y la finalización.
 *
 * No lee estado global, `sessionStorage` ni el DOM: todo entra inyectado, así
 * que se prueba con `node --test` sin navegador, sin red y sin Mongo.
 */

import { dividirTexto } from "../../../frontend/src/utils/dividirTexto.js";
import { LIMITE_PARTE } from "../config.js";
import { calcularHashSha256 } from "./hash.js";

/** Esperas entre reintentos de una misma parte, en milisegundos. */
export const ESPERAS_REINTENTO = [500, 1000, 2000];

/** Códigos que no se reintentan: el contenido o la sesión están mal. */
const ESTADOS_SIN_REINTENTO = new Set([400, 401, 403, 404, 409, 413, 422]);

/**
 * Un fallo de red (estado 0) o un 5xx sí se reintenta; un 4xx no.
 * @param {unknown} error
 * @returns {boolean}
 */
export function esReintentable(error) {
  const estado = Number(error?.estado);
  if (!Number.isFinite(estado)) return false;
  if (estado === 0) return true;
  return estado >= 500 && !ESTADOS_SIN_REINTENTO.has(estado);
}

function esperarReal(ms) {
  return new Promise((resolver) => setTimeout(resolver, ms));
}

/**
 * @param {{
 *   api: ReturnType<typeof import("../api/cliente.js").crearClienteApi>,
 *   texto: string,
 *   metadatos: { titulo: string, autor: string, anio: number, fuente_tipo: string, slug?: string },
 *   partes?: string[],
 *   dividir?: (texto: string, limite: number) => string[],
 *   limite?: number,
 *   calcularHash?: (texto: string) => Promise<string>,
 *   esperar?: (ms: number) => Promise<void>,
 *   maxIntentos?: number,
 *   libro?: { libro_id?: string, slug: string, carga_id: string },
 *   alCrearLibro?: (libro: { libro_id: string, slug: string, carga_id: string }) => void,
 *   alProgreso?: (progreso: {
 *     enviadas: number,
 *     total: number,
 *     porcentaje: number,
 *     parte?: number,
 *     partesRecibidas?: number[],
 *   }) => void,
 * }} opciones
 * @returns {Promise<{
 *   etapa: "completado" | "pausado" | "error",
 *   libro?: { libro_id: string, slug: string, carga_id: string },
 *   parte?: number,
 *   mensaje?: string,
 *   hash?: string,
 *   resultado?: unknown,
 * }>}
 */
export async function ejecutarCarga({
  api,
  texto,
  metadatos,
  partes,
  dividir = dividirTexto,
  limite = LIMITE_PARTE,
  calcularHash = calcularHashSha256,
  esperar = esperarReal,
  maxIntentos = 3,
  libro: libroPrevio = null,
  alCrearLibro = () => {},
  alProgreso = () => {},
}) {
  const partesEnviar = Array.isArray(partes) ? partes : dividir(texto, limite);
  const total = partesEnviar.length;

  if (!total) {
    return { etapa: "error", mensaje: "El texto no contiene partes para enviar." };
  }

  // 1. Libro borrador. Un fallo acá no se reintenta: sin libro no hay carga.
  //    En una reanudación ya existe, así que se recibe inyectado.
  let libro = libroPrevio;
  if (!libro) {
    try {
      libro = await api.crearLibro(metadatos);
      alCrearLibro(libro);
    } catch (error) {
      return {
        etapa: "error",
        mensaje: error?.message ?? "No se pudo crear el libro.",
      };
    }
  }

  // 2. Reanudación: qué partes ya están a salvo en el servidor.
  let yaRecibidas = new Set();
  try {
    const estado = await api.estadoCarga(libro.carga_id);
    const recibidas = Array.isArray(estado?.partes_recibidas) ? estado.partes_recibidas : [];
    yaRecibidas = new Set(recibidas.map(Number).filter((n) => n >= 1 && n <= total));
  } catch {
    // Si no se puede consultar, se intenta enviar todo; el servidor es
    // idempotente por parte (PUT), así que reenviar no duplica.
    yaRecibidas = new Set();
  }

  const informar = (enviadas, extra = {}) => {
    alProgreso({
      enviadas,
      total,
      porcentaje: Math.round((enviadas / total) * 100),
      ...extra,
    });
  };

  informar(yaRecibidas.size, { partesRecibidas: [...yaRecibidas] });

  // 3. Partes pendientes, en orden, con reintento solo para fallos transitorios.
  let enviadas = yaRecibidas.size;

  for (let numero = 1; numero <= total; numero += 1) {
    if (yaRecibidas.has(numero)) continue;

    let ultimoError = null;
    let enviada = false;

    for (let intento = 1; intento <= maxIntentos; intento += 1) {
      try {
        await api.subirParte(libro.carga_id, numero, {
          total,
          texto: partesEnviar[numero - 1],
        });
        enviada = true;
        break;
      } catch (error) {
        ultimoError = error;

        if (!esReintentable(error) || intento === maxIntentos) {
          return {
            etapa: "pausado",
            libro,
            parte: numero,
            mensaje: error?.message ?? `Falló el envío de la parte ${numero}.`,
          };
        }

        await esperar(ESPERAS_REINTENTO[intento - 1] ?? 2000);
      }
    }

    if (!enviada) {
      return {
        etapa: "pausado",
        libro,
        parte: numero,
        mensaje: ultimoError?.message ?? `Falló el envío de la parte ${numero}.`,
      };
    }

    enviadas += 1;
    informar(enviadas, { parte: numero });
  }

  // 4. Hash del texto completo y finalización.
  let hash;
  try {
    hash = await calcularHash(texto);
  } catch (error) {
    return {
      etapa: "error",
      libro,
      mensaje: error?.message ?? "No se pudo calcular el hash del texto.",
    };
  }

  try {
    const resultado = await api.finalizarCarga(libro.carga_id, hash);
    return { etapa: "completado", libro, hash, resultado };
  } catch (error) {
    return {
      etapa: "error",
      libro,
      hash,
      mensaje: error?.message ?? "No se pudo finalizar la carga.",
    };
  }
}
