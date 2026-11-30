/**
 * backoffice/test/archivo.test.js
 * ───────────────────────────────
 * T4 — Análisis puro del archivo .txt antes de cargarlo (C1).
 * Sin navegador, sin File/FileReader: recibe `{ nombre, texto }`.
 */

import test from "node:test";
import assert from "node:assert/strict";

import { analizarArchivo } from "../src/carga/archivo.js";

const TEXTO = "Párrafo de prueba con acentos y eñes.\n\nSegundo párrafo del libro.\n";

test("T4: devuelve nombre, bytes UTF-8, tamaño legible y cantidad de partes", () => {
  const analisis = analizarArchivo({ nombre: "libro.txt", texto: TEXTO });

  assert.equal(analisis.nombre, "libro.txt");
  assert.equal(analisis.bytes, new TextEncoder().encode(TEXTO).length);
  assert.ok(analisis.bytes > TEXTO.length, "las eñes/acentos ocupan más de un byte");
  assert.match(analisis.tamanoLegible, /^\d+(\.\d)? (B|KB|MB)$/);
  assert.equal(analisis.totalPartes, 1);
  assert.equal(analisis.avisoCodificacion, false);
});

test("T4: un texto grande se cuenta en partes sin superar el límite y con join exacto", () => {
  const parrafo = "Párrafo de prueba con acentos y eñes. ".repeat(100);
  const texto = `${parrafo}\n\n`.repeat(80);

  const analisis = analizarArchivo({ nombre: "grande.txt", texto });

  assert.ok(analisis.totalPartes >= 3);
  assert.equal(analisis.partes.length, analisis.totalPartes);
  for (const parte of analisis.partes) {
    assert.ok(parte.length <= 100_000, `parte de ${parte.length} caracteres`);
  }
  assert.equal(analisis.partes.join(""), texto);
});

test("T4: detecta BOM y carácter de reemplazo como aviso de codificación", () => {
  const conBom = analizarArchivo({ nombre: "bom.txt", texto: `\uFEFF${TEXTO}` });
  const conReemplazo = analizarArchivo({ nombre: "roto.txt", texto: `Texto con � roto.` });

  assert.equal(conBom.avisoCodificacion, true);
  assert.equal(conReemplazo.avisoCodificacion, true);
});

test("T4: rechaza archivos que no son .txt", () => {
  for (const nombre of ["libro.pdf", "libro", "libro.txt.exe"]) {
    assert.throws(
      () => analizarArchivo({ nombre, texto: TEXTO }),
      /\.txt/i,
      `debería rechazar ${nombre}`,
    );
  }
});

test("T4: acepta la extensión .TXT en mayúsculas", () => {
  const analisis = analizarArchivo({ nombre: "LIBRO.TXT", texto: TEXTO });

  assert.equal(analisis.nombre, "LIBRO.TXT");
  assert.equal(analisis.totalPartes, 1);
});

test("T4: rechaza un archivo vacío o con solo espacios", () => {
  assert.throws(() => analizarArchivo({ nombre: "vacio.txt", texto: "" }), /vac[ií]o/i);
  assert.throws(() => analizarArchivo({ nombre: "espacios.txt", texto: "   \n\n  " }), /vac[ií]o/i);
  assert.throws(() => analizarArchivo({ nombre: "bom-solo.txt", texto: "\uFEFF" }), /vac[ií]o/i);
});

test("T4: formatea el tamaño en KB y MB", () => {
  const kb = analizarArchivo({ nombre: "kb.txt", texto: "a".repeat(2_048) });
  const mb = analizarArchivo({ nombre: "mb.txt", texto: "a".repeat(1_500_000) });

  assert.match(kb.tamanoLegible, /KB$/);
  assert.match(mb.tamanoLegible, /MB$/);
});

test("T4: casos límite de un carácter y texto sin saltos de línea", () => {
  const unCaracter = analizarArchivo({ nombre: "uno.txt", texto: "a" });
  const sinSaltos = analizarArchivo({ nombre: "seguido.txt", texto: "Una sola línea sin saltos ni títulos." });

  assert.equal(unCaracter.totalPartes, 1);
  assert.equal(unCaracter.partes.join(""), "a");
  assert.equal(sinSaltos.totalPartes, 1);
  assert.equal(sinSaltos.partes[0], "Una sola línea sin saltos ni títulos.");
});
