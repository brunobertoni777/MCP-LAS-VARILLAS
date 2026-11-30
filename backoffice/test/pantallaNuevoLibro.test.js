/**
 * backoffice/test/pantallaNuevoLibro.test.js
 * ──────────────────────────────────────────
 * T7 — La pantalla es solo presentación: no llama a `fetch` ni importa
 * `dividirTexto`. Se comprueba sobre el código fuente, sin montar React.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const RUTA = new URL("../src/pantallas/PantallaNuevoLibro.jsx", import.meta.url);
const RUTA_BARRA = new URL("../src/componentes/BarraProgreso.jsx", import.meta.url);

test("T7: la pantalla no llama a fetch ni importa dividirTexto", () => {
  const fuente = readFileSync(RUTA, "utf8");

  assert.doesNotMatch(fuente, /\bfetch\s*\(/);
  assert.doesNotMatch(fuente, /dividirTexto/);
  assert.doesNotMatch(fuente, /crypto\.subtle/);
});

test("T7: la pantalla delega la API en el hook y el progreso en la barra", () => {
  const fuente = readFileSync(RUTA, "utf8");

  assert.match(fuente, /useCargaLibro|alAnalizar/);
  assert.match(fuente, /BarraProgreso/);
  assert.match(fuente, /VistaPreviaArchivo/);
});

test("T7: la barra de progreso anuncia los cambios con aria-live", () => {
  const fuente = readFileSync(RUTA_BARRA, "utf8");

  assert.match(fuente, /aria-live="polite"/);
  assert.match(fuente, /<progress/);
});
