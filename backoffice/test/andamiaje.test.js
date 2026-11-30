/**
 * backoffice/test/andamiaje.test.js
 * ──────────────────────────────────
 * T1 — Andamiaje: el proyecto existe, Vite está configurado con el puerto
 * 5174 + strictPort y el alias compartido, y la utilidad `dividirTexto` se
 * reutiliza desde `frontend/` sin copiarla.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { dividirTexto } from "../../frontend/src/utils/dividirTexto.js";

test("T1: vite.config.js fija el puerto 5174 con strictPort y el alias compartido", () => {
  const config = readFileSync(new URL("../vite.config.js", import.meta.url), "utf8");

  assert.match(config, /port:\s*5174/);
  assert.match(config, /strictPort:\s*true/);
  assert.match(config, /@compartido/);
  assert.match(config, /fs:\s*\{[\s\S]*allow:\s*\[[^\]]*"\.\."/);
});

test("T1: dividirTexto compartido divide 250.000 caracteres en 3 partes con join exacto", () => {
  const parrafo = "Párrafo de prueba con acentos y eñes. ".repeat(100);
  const texto = `${parrafo}\n\n`.repeat(80);

  assert.ok(texto.length > 250_000);

  const partes = dividirTexto(texto, 100_000);

  assert.ok(partes.length >= 3);
  for (const parte of partes) {
    assert.ok(parte.length <= 100_000, `parte de ${parte.length} caracteres`);
  }
  assert.equal(partes.join(""), texto);
});
