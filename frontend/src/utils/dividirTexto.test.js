import test from "node:test";
import assert from "node:assert/strict";
import { dividirTexto } from "./dividirTexto.js";

test("texto menor al límite devuelve una sola parte intacta", () => {
  const texto = "Este es un texto corto.\n\nCon dos párrafos.";
  const partes = dividirTexto(texto, 100_000);
  assert.deepEqual(partes, [texto]);
  assert.equal(partes.join(""), texto);
});

test("texto exacto al límite devuelve una sola parte intacta", () => {
  const texto = "a".repeat(100);
  const partes = dividirTexto(texto, 100);
  assert.equal(partes.length, 1);
  assert.equal(partes[0], texto);
  assert.equal(partes.join(""), texto);
});

test("párrafo más largo que el límite corta en fin de oración sin superar el límite", () => {
  const texto =
    "Primera oración completa. Segunda oración completa. Tercera oración completa.";
  const partes = dividirTexto(texto, 55);
  assert.ok(partes.length >= 2);
  for (const p of partes) {
    assert.ok(p.length <= 55, `Parte excede límite: ${p.length}`);
  }
  assert.ok(/[.!?]$/.test(partes[0].trimEnd()));
  assert.equal(partes.join(""), texto);
});

test("prioriza corte justo antes de título Markdown # o ##", () => {
  const bloque1 = "Oración de relleno para el primer capítulo. ".repeat(20) + "\n\n";
  const titulo = "# Capítulo II\n\n";
  const bloque2 = "Contenido del segundo capítulo que continúa aquí.";
  const texto = bloque1 + titulo + bloque2;

  const limite = bloque1.length + titulo.length + 10;
  const partes = dividirTexto(texto, limite);

  assert.equal(partes.length, 2);
  assert.equal(partes[0], bloque1);
  assert.ok(partes[1].startsWith("# Capítulo II"));
  assert.equal(partes.join(""), texto);
});

test("texto sin saltos de línea corta respetando oraciones o espacios", () => {
  const texto =
    "Uno dos tres cuatro cinco. Seis siete ocho nueve diez. Once doce trece catorce.";
  const partes = dividirTexto(texto, 35);
  assert.ok(partes.length >= 2);
  for (const p of partes) {
    assert.ok(p.length <= 35, `Parte excede límite: ${p.length}`);
  }
  assert.equal(partes.join(""), texto);
});

test("texto con acentos y eñes conserva integridad exacta", () => {
  const texto =
    "Crónica histórica de Las Varillas: años de fundación, cañaveral y tradición. ".repeat(
      10
    );
  const partes = dividirTexto(texto, 120);
  assert.ok(partes.length >= 2);
  for (const p of partes) {
    assert.ok(p.length <= 120, `Parte excede límite: ${p.length}`);
  }
  assert.equal(partes.join(""), texto);
});

test("Criterio B1: 350.000 chars con límite 100.000 genera 4 partes <= 100.000 y join exacto", () => {
  const parrafo =
    "Esta es una oración completa de prueba para rellenar el libro histórico. ".repeat(
      10
    ) + "\n\n";
  const repeticiones = Math.floor(350_000 / parrafo.length) + 1;
  let texto = parrafo.repeat(repeticiones).slice(0, 350_000);
  texto = texto.slice(0, -1) + ".";

  const partes = dividirTexto(texto, 100_000);

  assert.equal(partes.length, 4);
  for (const p of partes) {
    assert.ok(p.length <= 100_000, `Parte excede 100.000: ${p.length}`);
  }
  assert.equal(partes.join(""), texto);
});
