/**
 * backoffice/test/ejecutarCarga.test.js
 * ─────────────────────────────────────
 * T6 — Orquestador de carga (C2): dividir → crear libro → subir partes →
 * hash del texto completo → finalizar. Con `api`, `dividir`, `calcularHash` y
 * `esperar` inyectados: sin navegador, sin red y sin Mongo.
 */

import test from "node:test";
import assert from "node:assert/strict";

import { ejecutarCarga } from "../src/carga/ejecutarCarga.js";
import { calcularHashSha256 } from "../src/carga/hash.js";

const TEXTO = "Texto completo del libro.\n\nSegunda parte del libro.";
const PARTES = ["Texto completo del libro.", "Segunda parte del libro."];
const HASH = "a".repeat(64);

function apiFalsa({ recibidas = [], fallosPorParte = {}, errorCrear = null } = {}) {
  const llamadas = [];
  const partesRecibidas = [...recibidas];
  const intentos = {};

  const api = {
    async crearLibro(datos) {
      llamadas.push(["crearLibro", datos]);
      if (errorCrear) throw errorCrear;
      return { libro_id: "id-1", slug: "libro-a", carga_id: "carga-1" };
    },

    async estadoCarga(cargaId) {
      llamadas.push(["estadoCarga", cargaId]);
      return {
        carga_id: cargaId,
        total_partes: PARTES.length,
        partes_recibidas: [...partesRecibidas].sort((a, b) => a - b),
      };
    },

    async subirParte(cargaId, numero, cuerpo) {
      llamadas.push(["subirParte", cargaId, numero, cuerpo]);
      intentos[numero] = (intentos[numero] ?? 0) + 1;

      const fallo = fallosPorParte[numero];
      if (fallo && intentos[numero] <= fallo.veces) throw fallo.error;

      partesRecibidas.push(numero);
      return { ok: true };
    },

    async finalizarCarga(cargaId, hash) {
      llamadas.push(["finalizarCarga", cargaId, hash]);
      return { slug: "libro-a", fragmentos_creados: 7 };
    },
  };

  return { api, llamadas };
}

function errorConEstado(estado) {
  const error = new Error(`fallo ${estado}`);
  error.estado = estado;
  return error;
}

function ejecutar({ api, esperas = [], maxIntentos = 3, alProgreso, texto = TEXTO } = {}) {
  return ejecutarCarga({
    api,
    texto,
    metadatos: { titulo: "Libro", autor: "Autora", anio: 1950, fuente_tipo: "primaria" },
    dividir: () => PARTES,
    calcularHash: async () => HASH,
    esperar: async (ms) => {
      esperas.push(ms);
    },
    maxIntentos,
    alProgreso,
  });
}

test("T6: orden dividir → crearLibro → partes 1..N → hash → finalizar", async () => {
  const { api, llamadas } = apiFalsa();

  const resultado = await ejecutar({ api });

  assert.equal(resultado.etapa, "completado");
  assert.deepEqual(
    llamadas.map(([nombre]) => nombre),
    ["crearLibro", "estadoCarga", "subirParte", "subirParte", "finalizarCarga"],
  );
  assert.deepEqual(
    llamadas.filter(([nombre]) => nombre === "subirParte").map(([, , numero]) => numero),
    [1, 2],
  );
  assert.deepEqual(
    llamadas.filter(([nombre]) => nombre === "subirParte").map(([, , , cuerpo]) => cuerpo),
    [
      { total: 2, texto: PARTES[0] },
      { total: 2, texto: PARTES[1] },
    ],
  );
});

test("T6: despacha progreso después de cada parte y también el inicial", async () => {
  const { api } = apiFalsa();
  const progresos = [];

  await ejecutar({ api, alProgreso: (progreso) => progresos.push(progreso) });

  assert.deepEqual(
    progresos.map((p) => p.enviadas),
    [0, 1, 2],
  );
  assert.deepEqual(
    progresos.map((p) => p.porcentaje),
    [0, 50, 100],
  );
  assert.equal(progresos.every((p) => p.total === 2), true);
});

test("T6: un error transitorio reintenta con esperas 500/1000 y termina al tercer intento", async () => {
  const { api, llamadas } = apiFalsa({
    fallosPorParte: { 1: { veces: 2, error: errorConEstado(500) } },
  });
  const esperas = [];

  const resultado = await ejecutar({ api, esperas });

  assert.equal(resultado.etapa, "completado");
  assert.deepEqual(esperas, [500, 1000]);
  assert.equal(
    llamadas.filter(([nombre, , numero]) => nombre === "subirParte" && numero === 1).length,
    3,
  );
  assert.equal(llamadas.some(([nombre]) => nombre === "finalizarCarga"), true);
});

test("T6: 413/400/422 no se reintentan: pausa con mensaje y no finaliza", async () => {
  for (const estado of [400, 413, 422]) {
    const { api, llamadas } = apiFalsa({
      fallosPorParte: { 2: { veces: 99, error: errorConEstado(estado) } },
    });
    const esperas = [];

    const resultado = await ejecutar({ api, esperas });

    assert.equal(resultado.etapa, "pausado", `estado ${estado}`);
    assert.equal(resultado.parte, 2);
    assert.ok(resultado.mensaje.length > 0);
    assert.deepEqual(esperas, [], `no debe esperar con ${estado}`);
    assert.equal(
      llamadas.filter(([nombre, , numero]) => nombre === "subirParte" && numero === 2).length,
      1,
      `no debe reintentar con ${estado}`,
    );
    assert.equal(llamadas.some(([nombre]) => nombre === "finalizarCarga"), false);
  }
});

test("T6: reanudación de 4 partes con [1, 2] recibidas envía solo 3 y 4", async () => {
  const partes = ["p1", "p2", "p3", "p4"];
  const llamadas = [];

  const api = {
    async crearLibro() {
      return { libro_id: "id-1", slug: "libro-a", carga_id: "carga-1" };
    },
    async estadoCarga() {
      return { carga_id: "carga-1", total_partes: 4, partes_recibidas: [1, 2] };
    },
    async subirParte(cargaId, numero) {
      llamadas.push(numero);
      return { ok: true };
    },
    async finalizarCarga() {
      return { slug: "libro-a", fragmentos_creados: 1 };
    },
  };

  const resultado = await ejecutarCarga({
    api,
    texto: "irrelevante",
    metadatos: { titulo: "L", autor: "A", anio: 1950, fuente_tipo: "primaria" },
    dividir: () => partes,
    calcularHash: async () => HASH,
    esperar: async () => {},
  });

  assert.equal(resultado.etapa, "completado");
  assert.deepEqual(llamadas, [3, 4]);
});

test("T6: fallo de red al crear el libro no se reintenta y reporta error", async () => {
  const { api, llamadas } = apiFalsa({ errorCrear: errorConEstado(0) });
  const esperas = [];

  const resultado = await ejecutar({ api, esperas });

  assert.equal(resultado.etapa, "error");
  assert.ok(resultado.mensaje.length > 0);
  assert.deepEqual(esperas, []);
  assert.equal(llamadas.filter(([nombre]) => nombre === "crearLibro").length, 1);
  assert.equal(llamadas.some(([nombre]) => nombre === "finalizarCarga"), false);
});

test("T6: el hash se calcula sobre el texto completo y va en hexadecimal", async () => {
  const { api, llamadas } = apiFalsa();
  let textoHasheado = null;

  await ejecutarCarga({
    api,
    texto: TEXTO,
    metadatos: { titulo: "L", autor: "A", anio: 1950, fuente_tipo: "primaria" },
    dividir: () => PARTES,
    calcularHash: async (texto) => {
      textoHasheado = texto;
      return HASH;
    },
    esperar: async () => {},
  });

  assert.equal(textoHasheado, TEXTO);
  const finalizar = llamadas.find(([nombre]) => nombre === "finalizarCarga");
  assert.equal(finalizar[1], "carga-1");
  assert.equal(finalizar[2], HASH);
  assert.match(finalizar[2], /^[0-9a-f]{64}$/);
});

test("T6: agota los intentos y pausa sin finalizar", async () => {
  const { api, llamadas } = apiFalsa({
    fallosPorParte: { 1: { veces: 99, error: errorConEstado(503) } },
  });
  const esperas = [];

  const resultado = await ejecutar({ api, esperas, maxIntentos: 3 });

  assert.equal(resultado.etapa, "pausado");
  assert.deepEqual(esperas, [500, 1000]);
  assert.equal(
    llamadas.filter(([nombre, , numero]) => nombre === "subirParte" && numero === 1).length,
    3,
  );
  assert.equal(llamadas.some(([nombre]) => nombre === "finalizarCarga"), false);
});

test("T6: hash.js calcula SHA-256 hexadecimal del texto completo", async () => {
  const hash = await calcularHashSha256("abc");

  assert.equal(hash, "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
  assert.match(hash, /^[0-9a-f]{64}$/);
  assert.equal(await calcularHashSha256(""), "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
});
