/**
 * backoffice/test/pantallaLibros.test.js
 * ──────────────────────────────────────
 * T8 — Listado de libros y navegación (base de C3 y C4).
 * Se prueba la fábrica de estado/acciones, sin React y con API falsa.
 */

import test from "node:test";
import assert from "node:assert/strict";

import {
  estadoInicialLibros,
  reductorLibros,
} from "../src/libros/maquinaLibros.js";
import { crearControladorLibros } from "../src/libros/controladorLibros.js";
import { ErrorAPI } from "../src/api/errorApi.js";

const LIBROS = [
  {
    id: "1",
    slug: "libro-a",
    titulo: "Libro A",
    autor: "Autora",
    anio: 1950,
    fuente_tipo: "primaria",
    estado: "borrador",
    resumen: "",
    temas: [],
    creado: "2026-11-01T10:00:00",
    hash_texto: null,
  },
  {
    id: "2",
    slug: "libro-b",
    titulo: "Libro B",
    autor: "Autor",
    anio: 1990,
    fuente_tipo: "secundaria",
    estado: "publicado",
    resumen: "Resumen",
    temas: ["historia"],
    creado: "2026-11-02T10:00:00",
    hash_texto: "f".repeat(64),
  },
];

function apiFalsa({ libros = LIBROS, errorListar = null, detalle = null, errorAbrir = null } = {}) {
  const llamadas = [];

  return {
    llamadas,
    api: {
      async listarLibros() {
        llamadas.push(["listarLibros"]);
        if (errorListar) throw errorListar;
        return libros;
      },
      async obtenerLibro(slug) {
        llamadas.push(["obtenerLibro", slug]);
        if (errorAbrir) throw errorAbrir;
        return detalle;
      },
    },
  };
}

function controlador({ api, estado = estadoInicialLibros, sobre = {} } = {}) {
  const eventos = [];
  const abiertos = [];
  const control = crearControladorLibros({
    api,
    despachar: (evento) => eventos.push(evento),
    obtenerEstado: () => sobre.estado ?? estado,
    alVolverAClave: () => abiertos.push("clave"),
    alAbrirLibro: (slug) => abiertos.push(["abrir", slug]),
  });

  return {
    control,
    eventos,
    abiertos,
    plegado: () => eventos.reduce(reductorLibros, estadoInicialLibros),
  };
}

test("T8: cargar pide la lista y deja estado listo con estado, fecha y slug", async () => {
  const { api, llamadas } = apiFalsa();
  const { control, plegado } = controlador({ api });

  await control.cargar();

  assert.deepEqual(llamadas, [["listarLibros"]]);
  const estado = plegado();
  assert.equal(estado.etapa, "listo");
  assert.equal(estado.libros.length, 2);
  assert.equal(estado.libros[0].slug, "libro-a");
  assert.equal(estado.libros[0].estado, "borrador");
  assert.equal(estado.libros[1].estado, "publicado");
  assert.equal(estado.libros[1].creado, "2026-11-02T10:00:00");
});

test("T8: una lista vacía queda en estado vacío, no en error", async () => {
  const { api } = apiFalsa({ libros: [] });
  const { control, plegado } = controlador({ api });

  await control.cargar();

  const estado = plegado();
  assert.equal(estado.etapa, "vacio");
  assert.equal(estado.error, null);
  assert.deepEqual(estado.libros, []);
});

test("T8: abrir un libro pide el detalle y guarda la cantidad de fragmentos", async () => {
  const detalle = {
    libro: LIBROS[0],
    fragmentos: [{ id: "f1" }, { id: "f2" }, { id: "f3" }],
  };
  const { api, llamadas } = apiFalsa({ detalle });
  const { control, abiertos, plegado } = controlador({ api });

  await control.abrir("libro-a");

  assert.deepEqual(llamadas, [["obtenerLibro", "libro-a"]]);
  const estado = plegado();
  assert.equal(estado.seleccion.slug, "libro-a");
  assert.equal(estado.seleccion.cantidadFragmentos, 3);
  assert.equal(estado.seleccion.fragmentos.length, 3);
  assert.deepEqual(abiertos, [["abrir", "libro-a"]]);
});

test("T8: un doble clic en la misma tarjeta pide el detalle una sola vez", async () => {
  const detalle = { libro: LIBROS[0], fragmentos: [{ id: "f1" }] };
  const { api, llamadas } = apiFalsa({ detalle });
  let estado = estadoInicialLibros;
  const eventos = [];
  const control = crearControladorLibros({
    api,
    despachar: (evento) => {
      eventos.push(evento);
      estado = reductorLibros(estado, evento);
    },
    obtenerEstado: () => estado,
    alVolverAClave: () => {},
    alAbrirLibro: () => {},
  });

  await Promise.all([control.abrir("libro-a"), control.abrir("libro-a")]);

  assert.equal(llamadas.filter(([nombre]) => nombre === "obtenerLibro").length, 1);
});

test("T8: un 401 pide volver a la clave y no muestra la lista", async () => {
  const { api } = apiFalsa({ errorListar: new ErrorAPI("Clave inválida", { estado: 401 }) });
  const { control, abiertos, plegado } = controlador({ api });

  await control.cargar();

  const estado = plegado();
  assert.equal(estado.etapa, "error");
  assert.equal(estado.codigo, 401);
  assert.deepEqual(abiertos, ["clave"]);
});

test("T8: un error de red deja mensaje y permite reintentar", async () => {
  const { api } = apiFalsa({ errorListar: new ErrorAPI("Sin conexión", { estado: 0 }) });
  const { control, plegado } = controlador({ api });

  await control.cargar();
  const conError = plegado();

  assert.equal(conError.etapa, "error");
  assert.match(conError.error, /conexión/i);
  assert.equal(conError.codigo, 0);
});

test("T8: cargar de nuevo parte del estado listo o de error", async () => {
  const { api } = apiFalsa();
  const { control, plegado } = controlador({
    api,
    estado: { ...estadoInicialLibros, etapa: "error", error: "x", codigo: 0 },
  });

  await control.cargar();

  assert.equal(plegado().etapa, "listo");
  assert.equal(plegado().error, null);
});
