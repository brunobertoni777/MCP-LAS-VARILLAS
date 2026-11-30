/**
 * backoffice/src/carga/hash.js
 * ───────────────────────────
 * SHA-256 del texto completo del libro, con la Web Crypto del navegador
 * (`crypto.subtle`). Node también la expone como `globalThis.crypto`.
 *
 * Debe coincidir con el hash que el backend calcula al finalizar la carga
 * (spec 02, B3): el servidor rechaza con 400 si no coincide.
 */

/**
 * @param {string} texto Texto completo, no las partes.
 * @returns {Promise<string>} 64 caracteres hexadecimales en minúsculas.
 */
export async function calcularHashSha256(texto) {
  const datos = new TextEncoder().encode(String(texto ?? ""));
  const resumen = await globalThis.crypto.subtle.digest("SHA-256", datos);

  return Array.from(new Uint8Array(resumen))
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
}
