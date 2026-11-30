/**
 * backoffice/test/useCargaLibro.test.js
 * ─────────────────────────────────────
 * T7 — Controlador de la pantalla "Nuevo libro" (C1, C2).
 *
 * Se prueba la fábrica que usa el hook, sin React y sin navegador: `api`
 * falsa, `analizar` falso y `sessionStorage` simulado por funciones inyectadas.
 */

import test from "node:test";
import assert from "node:assert/strict";

import { crearControladorCarga } from "../src/hooks/useCargaLibro.js";
import { estadoInicial, reductorCarga } from "../src/carga/maquinaCarga.js";

const METADATOS = { titulo: "Libro", autor: "Autora", anio: 1950, fuente_tipo: "primaria" };

function apiFalsa({ recibidas = [], totalPartes = 2, falloParte = null } = {}) {
  const llamadas = [];

  return {
    llamadas,
    api: {
      async crearLibro(datos) {
        llamadas.push(["crearLibro", datos]);
        return { libro_id: "id-1", slug: "libro-a", carga_id: "carga-1" };
      },
      async estadoCarga(cargaId) {
        llamadas.push(["estadoCarga", cargaId]);
        return { carga_id: cargaId, total_partes: totalPartes, partes_recibidas: [...recibidas] };
      },
      async subirParte(cargaId, numero, cuerpo) {
        llamadas.push(["subirParte", cargaId, numero]);
        if (falloParte && falloParte.numero === numero) throw falloParte.error;
        return { ok: true };
      },
      async finalizarCarga(cargaId, hash) {
        llamadas.push(["finalizarCarga", cargaId, hash]);
        return { slug: "libro-a", fragmentos_creados: 5 };
      },
    },
  };
}

function controlador({ api, totalPartes = 2, etapa = "inactivo", guardadas = [], sobre = {} } = {}) {
  const eventos = [];
  const control = crearControladorCarga({
    api,
    despachar: (evento) => eventos.push(evento),
    obtenerEtapa: () => etapa,
    analizar: () => ({
      nombre: "libro.txt",
      bytes: 20,
      tamanoLegible: "20 B",
      totalPartes,
      avisoCodificacion: false,
    }),
    dividir: () => Array.from({ length: totalPartes }, (_, i) => `parte ${i + 1}`),
    calcularHash: async () => "b".repeat(64),
    esperar: async () => {},
    guardarCarga: (carga) => guardadas.push(carga),
    leerCarga: () => sobre.carga ?? null,
    olvidarCarga: () => {
      if (sobre) sobre.carga = null;
    },
  });

  const plegado = () => eventos.reduce(reductorCarga, estadoInicial);

  return { control, eventos, plegado, guardadas };
}

test("T7: analizarArchivo despacha ARCHIVO_ANALIZADO y no llama a la API", () => {
  const { api, llamadas } = apiFalsa();
  const { control, eventos, plegado } = controlador({ api, totalPartes: 3 });

  const analisis = control.analizarArchivo({ nombre: "libro.txt", texto: "texto" });

  assert.equal(analisis.totalPartes, 3);
  assert.equal(llamadas.length, 0);
  assert.equal(eventos.length, 1);
  assert.equal(eventos[0].tipo, "ARCHIVO_ANALIZADO");
  assert.equal(plegado().archivo.totalPartes, 3);
  assert.equal(plegado().partes.total, 3);
});

test("T7: un archivo inválido despacha ERROR y no deja archivo", () => {
  const { api, llamadas } = apiFalsa();
  const eventos = [];
  const control = crearControladorCarga({
    api,
    despachar: (evento) => eventos.push(evento),
    obtenerEtapa: () => "inactivo",
    analizar: () => {
      throw new Error("Solo se permiten archivos con extensión .txt.");
    },
    guardarCarga: () => {},
    leerCarga: () => null,
    olvidarCarga: () => {},
  });

  const analisis = control.analizarArchivo({ nombre: "libro.pdf", texto: "x" });

  assert.equal(analisis, null);
  assert.equal(llamadas.length, 0);
  assert.equal(eventos.at(-1).tipo, "ERROR");
  assert.match(eventos.at(-1).mensaje, /\.txt/);
});

test("T7: iniciar crea el libro, envía las partes, finaliza y deja el estado en completado", async () => {
  const { api, llamadas } = apiFalsa({ totalPartes: 2 });
  const { control, guardadas, plegado } = controlador({ api, totalPartes: 2 });

  control.analizarArchivo({ nombre: "libro.txt", texto: "texto irrelevante" });
  const resultado = await control.iniciar(METADATOS);

  assert.equal(resultado.etapa, "completado");
  assert.deepEqual(
    llamadas.map(([nombre]) => nombre),
    ["crearLibro", "estadoCarga", "subirParte", "subirParte", "finalizarCarga"],
  );
  assert.deepEqual(guardadas, [{ carga_id: "carga-1", slug: "libro-a" }]);

  const final = plegado();
  assert.equal(final.etapa, "completado");
  assert.equal(final.partes.enviadas, 2);
  assert.equal(final.resultado.fragmentos_creados, 5);
});

test("T7: reanudar usa el cargaId guardado y solo envía lo pendiente", async () => {
  const { api, llamadas } = apiFalsa({ recibidas: [1, 2], totalPartes: 3 });
  const sobre = { carga: { carga_id: "carga-9", slug: "libro-x" } };
  const { control, plegado } = controlador({ api, totalPartes: 3, sobre });

  control.analizarArchivo({ nombre: "libro.txt", texto: "texto" });
  const resultado = await control.reanudar(METADATOS);

  assert.equal(resultado.etapa, "completado");
  assert.equal(llamadas.some(([nombre]) => nombre === "crearLibro"), false);
  assert.deepEqual(
    llamadas.filter(([nombre]) => nombre === "subirParte").map(([, , numero]) => numero),
    [3],
  );
  assert.deepEqual(
    llamadas.find(([nombre]) => nombre === "finalizarCarga")?.slice(0, 2),
    ["finalizarCarga", "carga-9"],
  );
  assert.equal(plegado().partes.enviadas, 3);
  assert.equal(plegado().etapa, "completado");
});

test("T7: reanudar sin carga guardada despacha ERROR y no llama a la API", async () => {
  const { api, llamadas } = apiFalsa();
  const eventos = [];
  const control = crearControladorCarga({
    api,
    despachar: (evento) => eventos.push(evento),
    obtenerEtapa: () => "inactivo",
    analizar: () => ({ nombre: "a.txt", bytes: 1, tamanoLegible: "1 B", totalPartes: 1, avisoCodificacion: false }),
    guardarCarga: () => {},
    leerCarga: () => null,
    olvidarCarga: () => {},
  });

  control.analizarArchivo({ nombre: "a.txt", texto: "x" });
  const resultado = await control.reanudar(METADATOS);

  assert.equal(resultado.etapa, "error");
  assert.equal(llamadas.length, 0);
  assert.match(eventos.at(-1).mensaje, /carga guardada/i);
});

test("T7: una segunda llamada a iniciar mientras envía no crea otro libro", async () => {
  const { api, llamadas } = apiFalsa();
  const { control } = controlador({ api, etapa: "enviando" });

  control.analizarArchivo({ nombre: "libro.txt", texto: "texto" });
  const resultado = await control.iniciar(METADATOS);

  assert.equal(resultado.etapa, "ignorado");
  assert.equal(llamadas.length, 0);
});

test("T7: un 413 pausa el envío y despacha ENVIO_PAUSADO sin finalizar", async () => {
  const error = new Error("La parte enviada es demasiado grande.");
  error.estado = 413;
  const { api, llamadas } = apiFalsa({ falloParte: { numero: 2, error } });
  const { control, plegado } = controlador({ api, totalPartes: 3 });

  control.analizarArchivo({ nombre: "libro.txt", texto: "texto" });
  const resultado = await control.iniciar(METADATOS);

  assert.equal(resultado.etapa, "pausado");
  assert.equal(plegado().etapa, "pausado");
  assert.match(plegado().mensaje, /demasiado grande/);
  assert.equal(llamadas.some(([nombre]) => nombre === "finalizarCarga"), false);
});

test("T7: olvidar limpia la carga guardada y vuelve al estado inicial", () => {
  const { api } = apiFalsa();
  const sobre = { carga: { carga_id: "carga-9", slug: "libro-x" } };
  const { control, eventos, plegado } = controlador({ api, sobre });

  control.analizarArchivo({ nombre: "libro.txt", texto: "texto" });
  control.olvidar();

  assert.equal(sobre.carga, null);
  assert.equal(eventos.at(-1).tipo, "REINICIAR");
  assert.equal(plegado().etapa, "inactivo");
  assert.equal(plegado().archivo, null);
});
