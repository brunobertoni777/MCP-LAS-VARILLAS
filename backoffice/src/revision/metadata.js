/**
 * backoffice/src/revision/metadata.js
 * ───────────────────────────────────
 * T9 — Conversión entre el objeto `metadata` de un fragmento y los pares
 * clave/valor que edita la pantalla. Funciones puras: sin React, sin red.
 *
 * El valor de cada par se interpreta como JSON cuando es válido (`12`, `true`,
 * `{"a":1}`); si no lo es, se guarda como texto tal cual (`"acta"`).
 */

import { parsearValorJson } from "./maquinaRevision.js";

/**
 * Convierte `metadata` en filas editables. Los valores que no son texto se
 * serializan a JSON para que puedan volver a interpretarse al guardar.
 * @param {object|null|undefined} metadata
 * @returns {{ clave: string, valor: string }[]}
 */
export function metadataAPares(metadata) {
  if (!metadata || typeof metadata !== "object" || Array.isArray(metadata)) {
    return [];
  }

  return Object.entries(metadata).map(([clave, valor]) => ({
    clave,
    valor: typeof valor === "string" ? valor : JSON.stringify(valor),
  }));
}

/**
 * Convierte las filas editadas en el objeto `metadata` que espera la API.
 * Ignora claves vacías y lanza un error en español si una clave se repite.
 * @param {{ clave: string, valor: string }[]|null|undefined} pares
 * @returns {{ [clave: string]: unknown }}
 */
export function paresAMetadata(pares) {
  const metadata = {};
  const vistas = new Set();

  for (const par of pares ?? []) {
    const clave = String(par?.clave ?? "").trim();
    if (!clave) continue;
    if (vistas.has(clave)) {
      throw new Error(`La clave "${clave}" está repetida.`);
    }
    vistas.add(clave);
    metadata[clave] = parsearValorJson(String(par?.valor ?? ""));
  }

  return metadata;
}
