/**
 * backoffice/test/api.test.js
 * ────────────────────────────
 * T2 — Capa de acceso a la API, sin red y sin navegador.
 * Usa un `fetch` simulado que registra cada llamada.
 */

import test from "node:test";
import assert from "node:assert/strict";

import { crearClienteApi } from "../src/api/cliente.js";
import { ErrorAPI } from "../src/api/errorApi.js";

const CLAVE = "clave-de-prueba";
const BASE = "http://api.local";

function respuesta(cuerpo = null, { estado = 200 } = {}) {
  return {
    ok: estado >= 200 && estado < 300,
    status: estado,
    async json() {
      if (cuerpo === null) throw new Error("sin cuerpo");
      return cuerpo;
    },
  };
}

function fetchFalso(respondedor = () => respuesta({ ok: true })) {
  const llamadas = [];
  const impl = async (url, opciones = {}) => {
    llamadas.push({ url, ...opciones });
    return respondedor(url, opciones);
  };
  return { impl, llamadas };
}

function crearApi({ llamado, clave = CLAVE, respondedor } = {}) {
  const { impl, llamadas } = fetchFalso(respondedor);
  const api = crearClienteApi({
    fetchImpl: impl,
    obtenerClave: () => clave,
    baseUrl: BASE,
  });
  return { api, llamadas };
}

const CASOS = [
  ["listarLibros", [], "GET", "/api/admin/libros"],
  ["obtenerLibro", ["libro-a"], "GET", "/api/admin/libros/libro-a"],
  ["actualizarFragmento", ["libro-a_01", { titulo: "Otro" }], "PATCH", "/api/admin/fragmentos/libro-a_01"],
  ["crearLibro", [{ titulo: "T", autor: "A", anio: 2024, fuente_tipo: "primaria" }], "POST", "/api/admin/libros"],
  ["subirParte", ["carga-1", 2, { total: 4, texto: "abc" }], "PUT", "/api/admin/cargas/carga-1/partes/2"],
  ["estadoCarga", ["carga-1"], "GET", "/api/admin/cargas/carga-1"],
  ["finalizarCarga", ["carga-1", "abc123"], "POST", "/api/admin/cargas/carga-1/finalizar"],
  ["publicar", ["libro-a"], "POST", "/api/admin/libros/libro-a/publicar"],
  ["despublicar", ["libro-a"], "POST", "/api/admin/libros/libro-a/despublicar"],
  ["eliminar", ["libro-a"], "DELETE", "/api/admin/libros/libro-a"],
];

for (const [metodo, argumentos, verbo, ruta] of CASOS) {
  test(`T2: ${metodo} usa ${verbo} ${ruta}`, async () => {
    const { api, llamadas } = crearApi();

    await api[metodo](...argumentos);

    assert.equal(llamadas.length, 1);
    assert.equal(llamadas[0].url, `${BASE}${ruta}`);
    assert.equal(llamadas[0].method, verbo);
  });
}

test("T2: envía X-Admin-Key en cada petición", async () => {
  const { api, llamadas } = crearApi();

  await api.listarLibros();

  assert.equal(llamadas[0].headers["X-Admin-Key"], CLAVE);
});

test("T2: sin clave no llama a fetch y devuelve ErrorAPI 401", async () => {
  const { api, llamadas } = crearApi({ clave: null });

  await assert.rejects(
    () => api.listarLibros(),
    (error) => {
      assert.ok(error instanceof ErrorAPI);
      assert.equal(error.estado, 401);
      assert.match(error.message, /clave/i);
      return true;
    },
  );
  assert.equal(llamadas.length, 0);
});

test("T2: POST/PUT/PATCH envían JSON y Content-Type", async () => {
  const { api, llamadas } = crearApi();

  await api.subirParte("carga-1", 1, { total: 2, texto: "hola" });

  assert.equal(llamadas[0].headers["Content-Type"], "application/json");
  assert.deepEqual(JSON.parse(llamadas[0].body), { total: 2, texto: "hola" });
});

test("T2: GET/DELETE sin cuerpo no envían Content-Type", async () => {
  const { api, llamadas } = crearApi();

  await api.listarLibros();
  await api.eliminar("libro-a");

  for (const llamada of llamadas) {
    assert.equal(llamada.headers["Content-Type"], undefined);
    assert.equal(llamada.body, undefined);
  }
});

test("T2: parsea el JSON de una respuesta 200", async () => {
  const { api } = crearApi({
    respondedor: () => respuesta([{ slug: "libro-a" }]),
  });

  const libros = await api.listarLibros();

  assert.deepEqual(libros, [{ slug: "libro-a" }]);
});

test("T2: una respuesta 204 no rompe y devuelve null", async () => {
  const { api } = crearApi({ respondedor: () => respuesta(null, { estado: 204 }) });

  const resultado = await api.eliminar("libro-a");

  assert.equal(resultado, null);
});

test("T2: cada código HTTP produce ErrorAPI con estado y mensaje en español", async () => {
  const esperados = {
    401: /clave/i,
    404: /no (se encontr|encontr)/i,
    409: /conflicto|no se puede/i,
    413: /demasiado grande|excede/i,
    422: /inválid|datos/i,
    500: /servidor/i,
  };

  for (const [estado, patron] of Object.entries(esperados)) {
    const { api } = crearApi({
      respondedor: () => respuesta({ detail: "detalle del backend" }, { estado: Number(estado) }),
    });

    await assert.rejects(
      () => api.listarLibros(),
      (error) => {
        assert.ok(error instanceof ErrorAPI, `estado ${estado}: no es ErrorAPI`);
        assert.equal(error.estado, Number(estado));
        assert.match(error.message, patron);
        return true;
      },
    );
  }
});

test("T2: un fallo de red produce ErrorAPI de conexión, no un TypeError crudo", async () => {
  const { api } = crearApi({
    respondedor: () => {
      throw new TypeError("fetch failed");
    },
  });

  await assert.rejects(
    () => api.listarLibros(),
    (error) => {
      assert.ok(error instanceof ErrorAPI);
      assert.equal(error.estado, 0);
      assert.match(error.message, /conectar|conexión/i);
      return true;
    },
  );
});

test("T2: la clave nunca aparece en el mensaje de error", async () => {
  const secreto = "clave-super-secreta-xyz";
  const { api } = crearApi({
    clave: secreto,
    respondedor: () => respuesta({ detail: "Credenciales inválidas" }, { estado: 401 }),
  });

  await assert.rejects(
    () => api.listarLibros(),
    (error) => {
      assert.doesNotMatch(error.message, new RegExp(secreto));
      assert.doesNotMatch(String(error.stack ?? ""), new RegExp(secreto));
      return true;
    },
  );
});

test("T2: escapa los parámetros de ruta", async () => {
  const { api, llamadas } = crearApi();

  await api.obtenerLibro("libro con espacio");

  assert.equal(llamadas[0].url, `${BASE}/api/admin/libros/libro%20con%20espacio`);
});
