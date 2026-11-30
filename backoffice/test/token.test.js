/**
 * backoffice/test/token.test.js
 * ─────────────────────────────
 * T3 — Proveedor de la clave X-Admin-Key.
 * Se prueba con un `sessionStorage` falso: sin navegador, sin red y sin
 * `localStorage`.
 */

import test from "node:test";
import assert from "node:assert/strict";

import {
  crearProveedorToken,
  guardarClave,
  leerClave,
  olvidarClave,
} from "../src/token/proveedorToken.js";

function almacenFalso() {
  const datos = new Map();
  const llamadas = [];
  return {
    datos,
    llamadas,
    getItem(clave) {
      llamadas.push(["get", clave]);
      return datos.has(clave) ? datos.get(clave) : null;
    },
    setItem(clave, valor) {
      llamadas.push(["set", clave]);
      datos.set(clave, String(valor));
    },
    removeItem(clave) {
      llamadas.push(["remove", clave]);
      datos.delete(clave);
    },
  };
}

test("T3: guarda, lee y olvida la clave en el almacén inyectado", () => {
  const almacen = almacenFalso();
  const token = crearProveedorToken({ almacen });

  assert.equal(token.leerClave(), null);

  assert.equal(token.guardarClave("  clave-secreta  "), true);
  assert.equal(token.leerClave(), "clave-secreta");

  token.olvidarClave();
  assert.equal(token.leerClave(), null);
});

test("T3: una clave vacía o en blanco no se guarda", () => {
  const almacen = almacenFalso();
  const token = crearProveedorToken({ almacen });

  assert.equal(token.guardarClave("   "), false);
  assert.equal(token.leerClave(), null);
  assert.equal(almacen.llamadas.filter(([accion]) => accion === "set").length, 0);
});

test("T3: dos proveedores con almacenes distintos no comparten la clave", () => {
  const uno = crearProveedorToken({ almacen: almacenFalso() });
  const otro = crearProveedorToken({ almacen: almacenFalso() });

  uno.guardarClave("clave-uno");

  assert.equal(uno.leerClave(), "clave-uno");
  assert.equal(otro.leerClave(), null);
});

test("T3: el proveedor por defecto usa sessionStorage y nunca localStorage", () => {
  const sesion = almacenFalso();
  const local = almacenFalso();
  globalThis.sessionStorage = sesion;
  globalThis.localStorage = local;

  try {
    assert.equal(guardarClave("clave-de-sesion"), true);
    assert.equal(leerClave(), "clave-de-sesion");
    olvidarClave();
    assert.equal(leerClave(), null);

    assert.ok(sesion.llamadas.length > 0);
    assert.equal(local.llamadas.length, 0);
  } finally {
    delete globalThis.sessionStorage;
    delete globalThis.localStorage;
  }
});

test("T3: guardar, leer y olvidar no escriben la clave en la consola", () => {
  const registro = [];
  const original = { log: console.log, error: console.error, warn: console.warn };
  for (const metodo of Object.keys(original)) {
    console[metodo] = (...argumentos) => registro.push(argumentos.join(" "));
  }

  try {
    const token = crearProveedorToken({ almacen: almacenFalso() });
    token.guardarClave("clave-que-no-debe-loguearse");
    token.leerClave();
    token.olvidarClave();
  } finally {
    Object.assign(console, original);
  }

  assert.deepEqual(registro, []);
});
