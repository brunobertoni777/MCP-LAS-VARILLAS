/**
 * backoffice/test/revision.test.js
 * ────────────────────────────────
 * T9 — Armado del PATCH y estado del editor de fragmentos (C3).
 * Sin React y con API falsa.
 */

import test from "node:test";
import assert from "node:assert/strict";

import {
  aplicarEventoRevision,
  construirPatch,
  crearEstadoRevision,
  etiquetaRevision,
  parsearValorJson,
} from "../src/revision/maquinaRevision.js";
import { crearControladorRevision } from "../src/revision/controladorRevision.js";
import { metadataAPares, paresAMetadata } from "../src/revision/metadata.js";
import { ErrorAPI } from "../src/api/errorApi.js";

const FRAGMENTO = {
  id: "libro-a_01",
  libro_slug: "libro-a",
  orden: 1,
  seccion: "Origen",
  titulo: "Título original",
  contenido: "Texto del fragmento.",
  tags: ["historia", "riquelme"],
  metadata: { fuente: "acta", pagina: 3 },
  tagueo: { origen: "automatico", revisado: false },
};

function apiFalsa({ errorGuardar = null, respuesta = null } = {}) {
  const llamadas = [];
  return {
    llamadas,
    api: {
      async actualizarFragmento(id, cambios) {
        llamadas.push([id, cambios]);
        if (errorGuardar) throw errorGuardar;
        return respuesta ?? {
          fragmento: { ...FRAGMENTO, ...cambios },
          version: 8,
        };
      },
    },
  };
}

function controlador({ api, fragmento = FRAGMENTO } = {}) {
  let estado = crearEstadoRevision(fragmento);
  const control = crearControladorRevision({
    api,
    despachar: (evento) => {
      estado = aplicarEventoRevision(estado, evento);
    },
    obtenerEstado: () => estado,
  });

  return { ...control, estado: () => estado };
}

test("T9: editar solo el título envía { titulo } y ningún otro campo", async () => {
  const { api, llamadas } = apiFalsa();
  const { editar, guardar, estado } = controlador({ api });

  editar("titulo", "Título corregido");
  await guardar();

  assert.deepEqual(llamadas[0][1], { titulo: "Título corregido" });
  assert.equal(estado().version, 8);
  assert.equal(estado().actual.titulo, "Título corregido");
  assert.equal(estado().error, null);
});

test("T9: agregar y quitar tags envía el array resultante", async () => {
  const { api, llamadas } = apiFalsa();
  const { agregarTag, quitarTag, guardar } = controlador({ api });

  agregarTag("  Política  ");
  agregarTag("historia");
  quitarTag("riquelme");
  await guardar();

  assert.deepEqual(llamadas[0][1], { tags: ["historia", "Política"] });
});

test("T9: agregar un tag vacío o duplicado no cambia el patch", async () => {
  const { api, llamadas } = apiFalsa();
  const { agregarTag, guardar } = controlador({ api });

  agregarTag("   ");
  agregarTag("historia");
  const resultado = await guardar();

  assert.equal(resultado.etapa, "sin_cambios");
  assert.equal(llamadas.length, 0);
});

test("T9: editar metadata envía el objeto completo y conserva claves no tocadas", async () => {
  const { api, llamadas } = apiFalsa();
  const { cambiarMetadata, guardar } = controlador({ api });

  cambiarMetadata({ fuente: "acta", pagina: 12, tomo: "II" });
  await guardar();

  assert.deepEqual(llamadas[0][1].metadata, { fuente: "acta", pagina: 12, tomo: "II" });
});

test("T9: marcar revisado envía solo tagueo.revisado y no reenvía tags", async () => {
  const { api, llamadas } = apiFalsa();
  const { marcarRevisado, guardar } = controlador({ api });

  marcarRevisado();
  await guardar();

  assert.deepEqual(llamadas[0][1], { tagueo: { revisado: true } });
});

test("T9: un 422 conserva los valores editados y expone el mensaje", async () => {
  const error = new ErrorAPI("Los datos enviados no son válidos.", { estado: 422 });
  const { api, llamadas } = apiFalsa({ errorGuardar: error });
  const { editar, guardar, estado } = controlador({ api });

  editar("titulo", "Título con error");
  const resultado = await guardar();

  assert.equal(resultado.etapa, "error");
  assert.equal(llamadas.length, 1);
  assert.equal(estado().actual.titulo, "Título con error");
  assert.match(estado().error, /válidos/i);
  assert.equal(estado().guardando, false);
});

test("T9: la respuesta { fragmento, version } actualiza el fragmento mostrado", async () => {
  const { api } = apiFalsa({
    respuesta: {
      fragmento: { ...FRAGMENTO, titulo: "Nuevo", tags: ["nuevo"], tagueo: { origen: "manual", revisado: true } },
      version: 9,
    },
  });
  const { editar, guardar, estado } = controlador({ api });

  editar("titulo", "Nuevo");
  await guardar();

  assert.equal(estado().version, 9);
  assert.equal(estado().original.titulo, "Nuevo");
  assert.equal(estado().actual.titulo, "Nuevo");
  assert.deepEqual(estado().actual.tags, ["nuevo"]);
});

test("T9: sugerido y revisado se derivan de tagueo.revisado", () => {
  assert.equal(etiquetaRevision({ tagueo: { revisado: false } }), "sugerido");
  assert.equal(etiquetaRevision({ tagueo: { revisado: true } }), "revisado");
  assert.equal(etiquetaRevision({ tagueo: { revisado: false, origen: "manual" } }), "sugerido");
});

test("T9: no se permite un segundo guardado mientras hay uno en curso", async () => {
  let resolver;
  const llamadas = [];
  const api = {
    actualizarFragmento(id, cambios) {
      llamadas.push(cambios);
      return new Promise((res) => {
        resolver = () => res({ fragmento: { ...FRAGMENTO, ...cambios }, version: 1 });
      });
    },
  };
  let estado = crearEstadoRevision(FRAGMENTO);
  const control = crearControladorRevision({
    api,
    despachar: (evento) => {
      estado = aplicarEventoRevision(estado, evento);
    },
    obtenerEstado: () => estado,
  });

  control.editar("titulo", "Uno");
  const primero = control.guardar();
  const segundo = await control.guardar();

  assert.equal(segundo.etapa, "ignorado");
  assert.equal(llamadas.length, 1);

  resolver();
  await primero;
});

test("T9: metadataAPares y paresAMetadata conservan tipos y validan claves", () => {
  const pares = metadataAPares({ fuente: "acta", pagina: 3, tomo: { n: 2 } });
  assert.deepEqual(pares, [
    { clave: "fuente", valor: "acta" },
    { clave: "pagina", valor: "3" },
    { clave: "tomo", valor: '{"n":2}' },
  ]);

  assert.deepEqual(paresAMetadata(pares), {
    fuente: "acta",
    pagina: 3,
    tomo: { n: 2 },
  });

  // Las claves vacías se ignoran y las repetidas son un error en español.
  assert.deepEqual(
    paresAMetadata([
      { clave: " ", valor: "x" },
      { clave: "ok", valor: "texto libre" },
    ]),
    { ok: "texto libre" },
  );

  assert.throws(
    () =>
      paresAMetadata([
        { clave: "a", valor: "1" },
        { clave: "a", valor: "2" },
      ]),
    /repetida/i,
  );

  assert.deepEqual(metadataAPares(null), []);
});

test("T9: construirPatch ignora campos sin cambios y parsearValorJson valida JSON", () => {
  const estado = crearEstadoRevision(FRAGMENTO);
  assert.deepEqual(construirPatch(estado.original, estado.actual), {});

  const conCambio = aplicarEventoRevision(estado, {
    tipo: "CAMBIAR_CAMPO",
    campo: "contenido",
    valor: "Texto nuevo.",
  });
  assert.deepEqual(construirPatch(conCambio.original, conCambio.actual), {
    contenido: "Texto nuevo.",
  });

  assert.deepEqual(parsearValorJson("12"), 12);
  assert.deepEqual(parsearValorJson('{"a":1}'), { a: 1 });
  assert.equal(parsearValorJson("texto libre"), "texto libre");
});
