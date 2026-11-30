/**
 * backoffice/test/accionesLibro.test.js
 * ─────────────────────────────────────
 * T10 — Publicar, despublicar y eliminar (C4). Sin React, sin DOM y con API
 * falsa: se prueba el orden de llamadas, las confirmaciones y los errores.
 */

import test from "node:test";
import assert from "node:assert/strict";

import { ErrorAPI } from "../src/api/errorApi.js";
import {
  crearAccionesLibro,
  mensajeDeAccion,
} from "../src/libros/accionesLibro.js";
import {
  estadoInicialLibros,
  reductorLibros,
} from "../src/libros/maquinaLibros.js";

const LIBROS = [
  { slug: "libro-a", titulo: "Libro A", estado: "borrador" },
  { slug: "libro-b", titulo: "Libro B", estado: "publicado" },
];

function apiFalsa({ error = null, pendiente = false } = {}) {
  const llamadas = [];
  let resolver = null;

  const api = {
    publicar: (slug) => registrar("publicar", slug),
    despublicar: (slug) => registrar("despublicar", slug),
    eliminar: (slug) => registrar("eliminar", slug),
  };

  function registrar(accion, slug) {
    llamadas.push([accion, slug]);
    if (!pendiente) {
      if (error) return Promise.reject(error);
      return Promise.resolve({ ok: true, slug });
    }
    return new Promise((res) => {
      resolver = () => res({ ok: true, slug });
    });
  }

  return {
    api,
    llamadas,
    resolver: () => resolver?.(),
  };
}

function montar({ api, confirmar = () => true, alVolverAClave = () => {} } = {}) {
  let estado = { ...estadoInicialLibros, etapa: "listo", libros: LIBROS };
  const eventos = [];
  const recargas = [];

  const acciones = crearAccionesLibro({
    api,
    despachar: (evento) => {
      eventos.push(evento);
      estado = reductorLibros(estado, evento);
    },
    obtenerEstado: () => estado,
    recargar: async () => {
      recargas.push(true);
    },
    alVolverAClave,
    confirmar,
  });

  return {
    acciones,
    eventos,
    recargas,
    estado: () => estado,
  };
}

test("T10: publicar llama a la API y refresca la lista desde el servidor", async () => {
  const { api, llamadas } = apiFalsa();
  const { acciones, eventos, recargas, estado } = montar({ api });

  const resultado = await acciones.publicar("libro-a");

  assert.equal(resultado.etapa, "ok");
  assert.deepEqual(llamadas, [["publicar", "libro-a"]]);
  assert.equal(recargas.length, 1);
  assert.deepEqual(
    eventos.map((evento) => evento.tipo),
    ["MUTANDO", "MUTACION_OK"],
  );
  assert.equal(estado().mutando, null);
  assert.match(estado().aviso, /publicado/i);
});

test("T10: despublicar llama a la API y refresca la lista", async () => {
  const { api, llamadas } = apiFalsa();
  const { acciones, recargas } = montar({ api });

  await acciones.despublicar("libro-b");

  assert.deepEqual(llamadas, [["despublicar", "libro-b"]]);
  assert.equal(recargas.length, 1);
});

test("T10: eliminar solo llama a la API después de confirmar", async () => {
  const mensajes = [];
  const { api, llamadas } = apiFalsa();
  const { acciones } = montar({
    api,
    confirmar: (mensaje) => {
      mensajes.push(mensaje);
      return true;
    },
  });

  await acciones.eliminar("libro-a");

  assert.deepEqual(llamadas, [["eliminar", "libro-a"]]);
  assert.equal(mensajes.length, 1);
  assert.match(mensajes[0], /fragmentos/i);
  assert.match(mensajes[0], /no se puede deshacer/i);
});

test("T10: cancelar la confirmación no toca la API ni el estado", async () => {
  const { api, llamadas } = apiFalsa();
  const { acciones, eventos, estado } = montar({
    api,
    confirmar: () => false,
  });

  const resultado = await acciones.eliminar("libro-a");

  assert.equal(resultado.etapa, "cancelado");
  assert.equal(llamadas.length, 0);
  assert.equal(eventos.length, 0);
  assert.equal(estado().libros.length, 2);
});

test("T10: un 409 muestra el motivo del backend y no altera la lista", async () => {
  const error = new ErrorAPI("La operación entra en conflicto.", {
    estado: 409,
    detalle: { detail: "El libro no tiene fragmentos para publicar." },
  });
  const { api } = apiFalsa({ error });
  const { acciones, recargas, estado } = montar({ api });

  const resultado = await acciones.publicar("libro-a");

  assert.equal(resultado.etapa, "error");
  assert.match(resultado.mensaje, /no tiene fragmentos/i);
  assert.equal(recargas.length, 0);
  assert.deepEqual(estado().libros, LIBROS);
  assert.equal(estado().etapa, "listo");
  assert.match(estado().errorAccion, /no tiene fragmentos/i);
});

test("T10: un 404 muestra el motivo y conserva la lista", async () => {
  const error = new ErrorAPI("No se encontró el recurso solicitado.", {
    estado: 404,
    detalle: { detail: "Libro no encontrado." },
  });
  const { api } = apiFalsa({ error });
  const { acciones, estado } = montar({ api });

  const resultado = await acciones.eliminar("libro-a");

  assert.equal(resultado.etapa, "error");
  assert.equal(resultado.mensaje, "Libro no encontrado.");
  assert.deepEqual(estado().libros, LIBROS);
  assert.equal(estado().mutando, null);
  assert.equal(estado().codigoAccion, 404);
});

test("T10: un 401 vuelve a la pantalla de clave", async () => {
  const error = new ErrorAPI("Clave inválida", { estado: 401 });
  const { api } = apiFalsa({ error });
  let volvio = 0;
  const { acciones, estado } = montar({
    api,
    alVolverAClave: () => {
      volvio += 1;
    },
  });

  await acciones.publicar("libro-a");

  assert.equal(volvio, 1);
  assert.equal(estado().codigo, 401);
});

test("T10: la pantalla de publicación no pide una segunda confirmación", async () => {
  const confirmaciones = [];
  const { api, llamadas } = apiFalsa();
  const { acciones } = montar({
    api,
    confirmar: () => {
      confirmaciones.push(true);
      return false;
    },
  });

  const resultado = await acciones.publicar("libro-a", { confirmado: true });

  assert.equal(resultado.etapa, "ok");
  assert.equal(confirmaciones.length, 0);
  assert.deepEqual(llamadas, [["publicar", "libro-a"]]);
});

test("T10: mientras hay una mutación en curso se ignora otro clic", async () => {
  const { api, llamadas, resolver } = apiFalsa({ pendiente: true });
  const { acciones } = montar({ api });

  const primero = acciones.eliminar("libro-a");
  const segundo = await acciones.despublicar("libro-b");

  assert.equal(segundo.etapa, "ignorado");
  assert.deepEqual(llamadas, [["eliminar", "libro-a"]]);

  resolver();
  await primero;
});

test("T10: mensajeDeAccion prefiere el detail del backend", () => {
  assert.equal(
    mensajeDeAccion({ message: "genérico", detalle: { detail: "motivo" } }),
    "motivo",
  );
  assert.equal(mensajeDeAccion({ message: "genérico" }), "genérico");
  assert.match(mensajeDeAccion(null), /inesperado/i);
});
