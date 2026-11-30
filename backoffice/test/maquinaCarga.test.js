/**
 * backoffice/test/maquinaCarga.test.js
 * ────────────────────────────────────
 * T5 — Máquina de estados pura de la carga (C2): progreso, pausa y
 * reanudación, sin React, sin red y sin DOM.
 */

import test from "node:test";
import assert from "node:assert/strict";

import {
  estadoInicial,
  reductorCarga,
  porcentaje,
  partesPendientes,
} from "../src/carga/maquinaCarga.js";

function analizado(totalPartes = 4) {
  return reductorCarga(estadoInicial, {
    tipo: "ARCHIVO_ANALIZADO",
    archivo: { nombre: "libro.txt", bytes: 100, tamanoLegible: "100 B", totalPartes },
  });
}

function creando(totalPartes = 4) {
  return reductorCarga(analizado(totalPartes), { tipo: "INICIAR" });
}

function enviando(totalPartes = 4) {
  return reductorCarga(creando(totalPartes), {
    tipo: "LIBRO_CREADO",
    libro: { slug: "libro-a", cargaId: "carga-1" },
  });
}

function conPartes(numeros, totalPartes = 4) {
  return numeros.reduce(
    (estado, parte) => reductorCarga(estado, { tipo: "PARTE_ENVIADA", parte }),
    enviando(totalPartes),
  );
}

test("T5: el estado inicial está inactivo, sin archivo ni libro", () => {
  assert.equal(estadoInicial.etapa, "inactivo");
  assert.equal(estadoInicial.archivo, null);
  assert.equal(estadoInicial.libro, null);
  assert.equal(estadoInicial.partes.total, 0);
  assert.equal(estadoInicial.partes.enviadas, 0);
  assert.deepEqual(estadoInicial.partes.partesEnviadas, []);
});

test("T5: ARCHIVO_ANALIZADO guarda el archivo y el total de partes", () => {
  const estado = analizado(4);

  assert.equal(estado.archivo.nombre, "libro.txt");
  assert.equal(estado.partes.total, 4);
  assert.equal(estado.partes.enviadas, 0);
  assert.equal(estado.mensaje, null);
});

test("T5: LIBRO_CREADO guarda slug y cargaId y pasa a enviando", () => {
  const estado = enviando();

  assert.equal(estado.etapa, "enviando");
  assert.equal(estado.libro.slug, "libro-a");
  assert.equal(estado.libro.cargaId, "carga-1");
});

test("T5: PARTE_ENVIADA incrementa una sola vez aunque llegue repetida", () => {
  const una = conPartes([1]);
  const repetida = reductorCarga(una, { tipo: "PARTE_ENVIADA", parte: 1 });

  assert.equal(una.partes.enviadas, 1);
  assert.equal(repetida.partes.enviadas, 1);
  assert.deepEqual(repetida.partes.partesEnviadas, [1]);
});

test("T5: PARTE_FALLIDA registra intentos y no duplica la parte fallida", () => {
  const unaVez = reductorCarga(enviando(), { tipo: "PARTE_FALLIDA", parte: 2 });
  const dosVeces = reductorCarga(unaVez, { tipo: "PARTE_FALLIDA", parte: 2 });

  assert.equal(dosVeces.partes.intentosPorParte[2], 2);
  assert.deepEqual(dosVeces.partes.fallidas, [2]);
  assert.equal(dosVeces.partes.enviadas, 0);
});

test("T5: ENVIO_PAUSADO conserva cargaId y lo enviado; REANUDAR vuelve a enviando", () => {
  const pausado = reductorCarga(conPartes([1, 2]), {
    tipo: "ENVIO_PAUSADO",
    mensaje: "Falló la parte 3.",
  });

  assert.equal(pausado.etapa, "pausado");
  assert.equal(pausado.libro.cargaId, "carga-1");
  assert.equal(pausado.partes.enviadas, 2);
  assert.equal(pausado.mensaje, "Falló la parte 3.");

  const reanudado = reductorCarga(pausado, { tipo: "REANUDAR" });

  assert.equal(reanudado.etapa, "enviando");
  assert.equal(reanudado.partes.enviadas, 2);
  assert.equal(reanudado.mensaje, null);
});

test("T5: REANUDAR fuera de pausado no cambia el estado", () => {
  const estado = enviando();

  assert.equal(reductorCarga(estado, { tipo: "REANUDAR" }), estado);
});

test("T5: FINALIZANDO solo con todas las partes enviadas", () => {
  const incompleto = reductorCarga(conPartes([1, 2]), { tipo: "FINALIZANDO" });
  const completo = reductorCarga(conPartes([1, 2, 3, 4]), { tipo: "FINALIZANDO" });

  assert.equal(incompleto.etapa, "enviando");
  assert.equal(completo.etapa, "finalizando");
});

test("T5: COMPLETADO solo es válido desde finalizando", () => {
  const desdeEnviando = reductorCarga(conPartes([1, 2, 3, 4]), {
    tipo: "COMPLETADO",
    resultado: { slug: "libro-a", fragmentosCreados: 9 },
  });
  const finalizando = reductorCarga(conPartes([1, 2, 3, 4]), { tipo: "FINALIZANDO" });
  const completado = reductorCarga(finalizando, {
    tipo: "COMPLETADO",
    resultado: { slug: "libro-a", fragmentosCreados: 9 },
  });

  assert.equal(desdeEnviando.etapa, "enviando");
  assert.equal(completado.etapa, "completado");
  assert.equal(completado.resultado.fragmentosCreados, 9);
});

test("T5: después de completado ningún evento cambia el estado", () => {
  const finalizando = reductorCarga(conPartes([1, 2, 3, 4]), { tipo: "FINALIZANDO" });
  const completado = reductorCarga(finalizando, {
    tipo: "COMPLETADO",
    resultado: { slug: "libro-a", fragmentosCreados: 9 },
  });

  for (const evento of [
    { tipo: "PARTE_ENVIADA", parte: 1 },
    { tipo: "ENVIO_PAUSADO", mensaje: "x" },
    { tipo: "REANUDAR" },
    { tipo: "ERROR", mensaje: "x" },
  ]) {
    assert.equal(reductorCarga(completado, evento), completado);
  }
});

test("T5: ERROR pasa a error con mensaje y no borra lo enviado", () => {
  const estado = reductorCarga(conPartes([1]), { tipo: "ERROR", mensaje: "Sin conexión." });

  assert.equal(estado.etapa, "error");
  assert.equal(estado.mensaje, "Sin conexión.");
  assert.equal(estado.partes.enviadas, 1);
});

test("T5: invariantes de progreso (enviadas <= total, nunca decrece)", () => {
  let estado = enviando(3);

  for (const parte of [1, 1, 2, 3, 3, 2]) {
    const anterior = estado.partes.enviadas;
    estado = reductorCarga(estado, { tipo: "PARTE_ENVIADA", parte });
    assert.ok(estado.partes.enviadas >= anterior);
    assert.ok(estado.partes.enviadas <= estado.partes.total);
  }

  assert.equal(estado.partes.enviadas, 3);
});

test("T5: porcentaje y partesPendientes se derivan del estado", () => {
  const estado = conPartes([1, 2], 4);

  assert.equal(porcentaje(estado), 50);
  assert.deepEqual(partesPendientes(estado), [3, 4]);
  assert.equal(porcentaje(estadoInicial), 0);
  assert.deepEqual(partesPendientes(estadoInicial), []);
});

test("T5: el reducer no muta el estado anterior", () => {
  const anterior = enviando(2);
  const copia = structuredClone(anterior);

  reductorCarga(anterior, { tipo: "PARTE_ENVIADA", parte: 1 });

  assert.deepEqual(anterior, copia);
});
