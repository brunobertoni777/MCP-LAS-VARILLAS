/**
 * backoffice/src/config.js
 * ────────────────────────
 * Configuración de la app. La URL del backend se toma de VITE_API_URL
 * (ver backoffice/.env.example) y nunca contiene secretos.
 */

const entorno = import.meta.env ?? {};

export const API_URL = entorno.VITE_API_URL ?? "http://127.0.0.1:8000";

// Límite de transporte del front: por debajo del tope de 150.000 del servidor
// (config.py: MAX_PARTE_CHARS), para evitar un 413 a mitad de la carga.
export const LIMITE_PARTE = 100_000;
