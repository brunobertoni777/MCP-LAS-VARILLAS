# Plan 04 — Backoffice: carga, revisión y publicación
# Taller MCP 3 · Las Varillas Digital

**Derivado de:** `specs/04-backoffice/spec.md` (criterios C1–C5)
**Precondición:** specs 01, 02 y 03 verificadas y aprobadas.
**Estado:** PROPUESTO — pendiente de aprobación antes de escribir código.

---

## Enfoque

Se crea una segunda aplicación Vite + React en `backoffice/`, independiente de `frontend/`, que corre en `http://localhost:5174` con `strictPort`. La app se organiza en tres capas: **acceso a la API** (un único módulo con URLs, cabecera `X-Admin-Key` y traducción de errores), **lógica de carga** (funciones puras + un hook que orquesta dividir → crear libro → enviar partes → reintentar → reanudar → finalizar) y **pantallas** (Libros, Nuevo libro, Revisión, Publicar). Ningún componente visual hace `fetch` ni calcula particiones: solo pinta estado y llama acciones.

La utilidad de división **no se duplica**: se importa `frontend/src/utils/dividirTexto.js` mediante un alias de Vite. El hash SHA-256 se calcula en el navegador con `crypto.subtle.digest("SHA-256", ...)` (localhost es contexto seguro) y se envía en el `finalizar`. El backend no cambia.

---

## Piezas

| Pieza (archivo/módulo) | Responsabilidad | Criterios que cubre |
|---|---|---|
| `backoffice/package.json` | Scripts `dev`, `build`, `preview`, `test`; dependencias mínimas (React, Vite) | — |
| `backoffice/vite.config.js` | Puerto 5174 + `strictPort`, alias `@compartido` → `../frontend/src`, `server.fs.allow: ['..']`, plugin React | — |
| `backoffice/index.html`, `src/main.jsx`, `src/App.jsx` | Punto de entrada y navegación por estado entre las 4 pantallas | C1–C5 |
| `src/config.js` | URL base del backend desde `VITE_API_URL` (default `http://127.0.0.1:8000`), límite de parte (100.000) | C1, C2 |
| `src/api/cliente.js` | `crearClienteApi({ fetchImpl, obtenerClave, baseUrl })`; inyecta `X-Admin-Key`, parsea JSON, normaliza errores (`ErrorAPI` con `estado`, `codigo`, `mensaje`) | C2–C5 |
| `src/api/errorApi.js` | Clase `ErrorAPI` y mapa de mensajes por código HTTP (401, 404, 409, 413, 422, 500) | C5 |
| `src/token/proveedorToken.js` | Lectura/escritura/borrado de la clave en `sessionStorage` (clave de almacenamiento propia), sin logs | C5 |
| `src/carga/archivo.js` | Análisis puro de archivo: nombre, tamaño legible, detección de BOM/`�`, textos no permitidos; delega la división en `dividirTexto` | C1 |
| `src/carga/maquinaCarga.js` | Reducer puro: estados y transiciones del envío (planificar, enviar, fallar, reintentar, pausar, reanudar, finalizar) | C2 |
| `src/carga/ejecutarCarga.js` | Orquestador asíncrono con dependencias inyectadas (`api`, `dividir`, `hash`, `esperar`) que despacha eventos al reducer | C2 |
| `src/carga/hash.js` | Cálculo de SHA-256 sobre el texto completo con `crypto.subtle` | C2 |
| `src/hooks/useCargaLibro.js` | Envuelve reducer + orquestador para React; expone estado y acciones | C2 |
| `src/pantallas/PantallaLibros.jsx` | Lista admin, estado, cantidad de fragmentos, fecha; acciones de estado | C3, C4 |
| `src/pantallas/PantallaNuevoLibro.jsx` | Formulario + selector `.txt` + vista previa + progreso + reanudar | C1, C2 |
| `src/pantallas/PantallaRevision.jsx` | Detalle del libro y edición de fragmentos | C3 |
| `src/pantallas/PantallaClave.jsx` | Ingreso y validación de la clave; mensaje ante `401` | C5 |
| `src/componentes/` | Presentacionales reutilizables (barra de progreso, aviso, tarjeta de libro, editor de tags, editor de metadata) | C1–C4 |
| `backoffice/test/*.test.js` | Tests con `node --test` sobre capas puras y API con `fetch` falso | C1–C5 |

### Árbol propuesto

```
backoffice/
├── package.json
├── vite.config.js
├── index.html
├── .env.example                     # VITE_API_URL=http://127.0.0.1:8000
├── src/
│   ├── main.jsx
│   ├── App.jsx
│   ├── config.js
│   ├── api/
│   │   ├── cliente.js
│   │   └── errorApi.js
│   ├── token/
│   │   └── proveedorToken.js
│   ├── carga/
│   │   ├── archivo.js
│   │   ├── maquinaCarga.js
│   │   ├── ejecutarCarga.js
│   │   └── hash.js
│   ├── hooks/
│   │   └── useCargaLibro.js
│   ├── pantallas/
│   │   ├── PantallaClave.jsx
│   │   ├── PantallaLibros.jsx
│   │   ├── PantallaNuevoLibro.jsx
│   │   └── PantallaRevision.jsx
│   └── componentes/
└── test/
    ├── api.test.js
    ├── archivo.test.js
    ├── maquinaCarga.test.js
    ├── ejecutarCarga.test.js
    └── token.test.js
```

> Solo `test/` importa módulos `.js`; los componentes `.jsx` no se importan desde `node --test`. La lógica con criterios verificables vive en `.js` puros justamente para poder probarla sin navegador.

---

## Reutilización de `dividirTexto` (sin duplicar)

**Elegido:** importación directa del archivo existente mediante alias de Vite.

```js
// backoffice/vite.config.js (extracto)
resolve: {
  alias: { "@compartido": fileURLToPath(new URL("../frontend/src", import.meta.url)) },
},
server: {
  port: 5174,
  strictPort: true,
  fs: { allow: [".."] }, // permite servir archivos fuera del root de backoffice
},
```

- En la app: `import { dividirTexto } from "@compartido/utils/dividirTexto.js"`.
- En los tests de `node --test` (sin Vite): `import { dividirTexto } from "../../frontend/src/utils/dividirTexto.js"`. Si se prefiere un único mecanismo, `package.json` puede declarar `"imports": { "#compartido/*": "../frontend/src/*" }`; se elige una sola forma al implementar T4 y se documenta.
- **No** se copia el archivo ni se modifica `frontend/`.

| Alternativa | Por qué se descarta |
|---|---|
| Copiar `dividirTexto.js` dentro de `backoffice/` | Duplica la lógica y los tests; los límites pueden divergir. La spec lo prohíbe. |
| Mover la utilidad a `shared/` y actualizar `frontend/` | Cambia `frontend/` (fuera de alcance de esta spec) y rompe la precondición de no tocarlo. Queda como línea futura si aparece un tercer consumidor. |
| Publicar un paquete interno (workspace npm) | Sobredimensionado para dos apps y un solo archivo; agrega configuración de monorepo. |

**Riesgo:** Vite bloquea por defecto archivos fuera del root; se resuelve con `server.fs.allow: [".."]` y se verifica con `npm run dev` (T1). Si en el futuro se restringe el acceso al filesystem, la alternativa es `shared/`.

---

## Almacenamiento de la clave `X-Admin-Key`

| Criterio | (A) Solo en memoria | (B) `sessionStorage` |
|---|---|---|
| Sobrevive recarga de página | No | Sí (misma pestaña) |
| Permite reanudar una carga cortada tras recargar | No (hay que reingresar la clave) | Sí |
| Se borra al cerrar la pestaña | Sí | Sí |
| Visible para JavaScript de la página (riesgo XSS) | Sí, pero no persiste | Sí, mientras viva la pestaña |
| Riesgo de quedar en disco | No | Mínimo (lo administra el navegador por pestaña) |
| Complejidad | Baja | Baja |

**Elegido: (B) `sessionStorage`.**
Motivo: el caso de uso principal incluye **reanudar una carga interrumpida**, que puede requerir recargar la página; con (A) el operador tendría que reingresar la clave y perdería el flujo. `sessionStorage` está acotado a la pestaña, no se comparte entre pestañas ni orígenes y se limpia al cerrarla, lo que es proporcional al riesgo de una herramienta interna.

**Mitigaciones y condiciones:**
1. La clave nunca se escribe en el código ni en `.env.example` del front; se pide en `PantallaClave`.
2. Se guarda solo en `sessionStorage` bajo una clave propia (por ejemplo `lasvarillas.adminKey`), nunca en `localStorage`.
3. Todo texto del corpus se renderiza como texto (sin `dangerouslySetInnerHTML`), que es la vía real de XSS en esta app.
4. No se registra la clave en `console.*`; los errores solo indican "clave inválida".
5. Un botón "Olvidar clave" la borra de `sessionStorage` y vuelve a `PantallaClave`.
6. El proveedor de token es una pieza aislada (`src/token/proveedorToken.js`), de modo que cambiar a (A) — memoria en un contexto React — es un cambio local si el docente lo pide.

**Alternativa descartada explícitamente:** `localStorage` (persiste más allá de la pestaña y en equipos compartidos) y clave embebida en el bundle (prohibida por la spec y por `CLAUDE.md`).

---

## Capa de acceso a la API

Un solo módulo, creado por una fábrica para poder inyectar dobles en tests:

```js
const api = crearClienteApi({
  baseUrl: import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000",
  obtenerClave: () => leerClave(),   // sessionStorage en runtime; doble en tests
  fetchImpl: fetch,                  // doble en tests
});
```

Métodos (nombres en español, contrato exacto de la spec 03):

| Método | Ruta |
|---|---|
| `listarLibros()` | `GET /api/admin/libros` |
| `obtenerLibro(slug)` | `GET /api/admin/libros/{slug}` |
| `actualizarFragmento(fragmentoId, cambios)` | `PATCH /api/admin/fragmentos/{fragmento_id}` |
| `crearLibro(datos)` | `POST /api/admin/libros` |
| `subirParte(cargaId, n, { total, texto })` | `PUT /api/admin/cargas/{carga_id}/partes/{n}` |
| `estadoCarga(cargaId)` | `GET /api/admin/cargas/{carga_id}` |
| `finalizarCarga(cargaId, hashSha256)` | `POST /api/admin/cargas/{carga_id}/finalizar` |
| `publicar(slug)` | `POST /api/admin/libros/{slug}/publicar` |
| `despublicar(slug)` | `POST /api/admin/libros/{slug}/despublicar` |
| `eliminar(slug)` | `DELETE /api/admin/libros/{slug}` |

Reglas:
- Agrega `X-Admin-Key` solo si hay clave; si no, lanza `ErrorAPI` local con `estado: 401` y mensaje "Ingresá la clave de administrador."
- No agrega `Content-Type: application/json` en `GET`/`DELETE` sin cuerpo (evita preflight innecesario); sí en `POST`/`PUT`/`PATCH` con cuerpo.
- Parsea JSON solo si hay cuerpo; tolera respuestas vacías.
- Convierte errores HTTP en `ErrorAPI { estado, codigo, mensaje, detalle }`, con mensajes en español por código (`401` → pedir clave; `404` → no encontrado; `409` → conflicto; `413` → parte demasiado grande; `422` → datos inválidos).
- **No** reintenta por sí mismo: los reintentos son política de la capa de carga (para no reintentar operaciones no idempotentes como `POST /libros`).

---

## Lógica de carga: máquina de estados + orquestador

El flujo se separa en dos piezas para poder probarlo sin React y sin navegador.

### Estado (`maquinaCarga.js`)

```js
{
  etapa: "inactivo" | "leyendo" | "creando" | "enviando" | "pausado"
       | "finalizando" | "completado" | "error",
  archivo: { nombre, bytes, totalPartes, avisoCodificacion } | null,
  libro: { slug, cargaId } | null,
  partes: { total, enviadas, intentosPorParte: {}, fallidas: [] },
  mensaje: string | null,
  resultado: { fragmentosCreados, slug } | null,
}
```

Eventos: `ARCHIVO_ANALIZADO`, `LIBRO_CREADO`, `PARTE_ENVIADA`, `PARTE_FALLIDA`, `ENVIO_PAUSADO`, `REANUDAR`, `FINALIZANDO`, `COMPLETADO`, `ERROR`.

Invariantes que se prueban:
- `enviadas` nunca decrece ni supera `total`.
- Una parte no se cuenta dos veces al reintentar (se reemplaza su estado, no se suma).
- `pausado` conserva `libro.cargaId` y las partes ya enviadas para reanudar.
- `completado` solo se alcanza después de `finalizar` con `ok: true`.

### Orquestador (`ejecutarCarga.js`)

```js
async function ejecutarCarga({
  api,                // doble en tests
  dividir,            // dividirTexto (o doble)
  calcularHash,       // crypto.subtle (o doble)
  esperar,            // (ms) => Promise (doble inmediato en tests)
  archivoTexto,
  datosLibro,
  limitePartes,
  despachar,          // (evento) => void
  maxIntentos = 3,
})
```

Pasos:
1. `dividirTexto(texto, limite)` → partes (B1 ya probado en Parte 02).
2. `api.crearLibro(datosLibro)` → `{ libro_id, slug, carga_id }`.
3. Si se reanuda: `api.estadoCarga(cargaId)` → `partes_recibidas`; enviar solo las que faltan.
4. Por cada parte pendiente: `api.subirParte(...)`; si falla con error transitorio (red, `5xx`), reintentar hasta `maxIntentos` con espera creciente (por ejemplo 500 ms, 1 s, 2 s). Un `413`/`400`/`401`/`404` no se reintenta: pausa con mensaje.
5. `calcularHash(texto)` con SHA-256.
6. `api.finalizarCarga(cargaId, hash)` → `{ fragmentos_creados }`.
7. `despachar(COMPLETADO)`; refrescar la lista de libros desde el servidor.

**No** se reintenta `crearLibro` automáticamente (podría crear duplicados si la respuesta se perdió); si falla, se muestra el error y el operador decide.

### Hook (`useCargaLibro.js`)

Envuelve `useReducer(reductorCarga, estadoInicial)` y expone `{ estado, analizarArchivo, iniciar, reanudar, olvidar }`. No contiene reglas de negocio: solo conecta archivo/API/hash reales con el orquestador y aplica `AbortController`/bandera de desmontaje para no despachar tras salir de la pantalla.

---

## Pantallas y navegación

- **Navegación por estado** en `App.jsx` (`"libros" | "nuevo" | "revision" | "clave"`), sin `react-router`: cuatro pantallas y sin URLs profundas requeridas.
- **Guardia de clave:** si no hay clave en `sessionStorage`, se muestra `PantallaClave`; cualquier `401` devuelve a ella con el mensaje "La clave no es válida."
- **PantallaLibros:** carga `GET /api/admin/libros` al entrar y tras cada mutación; muestra estado, cantidad de fragmentos (`fragmentos` del detalle; si se quiere evitar N+1, se calcula al abrir) y fecha. Acciones de estado con confirmación.
  - Para la cantidad de fragmentos se abre el detalle del libro (la lista admin no la trae); se hace al abrir cada tarjeta y se cachea por slug en memoria. Es un N+1 aceptable para el corpus del taller; si molesta, se documenta como línea futura.
- **PantallaNuevoLibro:** formulario validado en cliente (título, autor, año, tipo de fuente); selector `.txt`; vista previa (C1); barra de progreso (C2); botón "Reanudar" si hay `cargaId` guardado en el estado de la pestaña.
- **PantallaRevision:** carga `GET /api/admin/libros/{slug}`; lista por `orden`; edición por fragmento con guardado explícito; "sugerido/revisado" desde `tagueo.revisado`; tras guardar usa la respuesta (`{fragmento, version}`) y **no** infiere.
  - Tags: entrada por coma o por chips; se envía el array; se muestra la respuesta normalizada.
  - `metadata`: editor de pares clave/valor con validación de JSON; al guardar se envía el objeto completo.
- **Publicar (C4):** dentro de la tarjeta/Detalle del libro: editar `resumen` (vía `PATCH`? **no existe** endpoint de libro; el resumen se define al crear). **Decisión:** como la spec 03 no expone `PATCH /api/admin/libros/{slug}`, el resumen editable en la pantalla de publicación queda **limitado a lo que ya se envía al crear**; si se necesita editar después, se abre una spec de backend. Se anota como limitación y pregunta abierta.

> **Corrección de alcance:** el taller (6.1.4) pide "permite editar el resumen del libro y sube meta.version" al publicar, pero la spec 03 verificada **no** incluye un endpoint para editar el libro. Este plan no inventa esa ruta: el resumen se carga al crear el libro y se muestra en la confirmación de publicación; la edición posterior queda fuera hasta que exista contrato en el backend.

---

## Decisiones y alternativas descartadas

| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| App nueva `backoffice/` con Vite + React | Reutilizar `frontend/` con dos entradas | La spec 03 y el taller separan dos apps y dos puertos; mezclar raíces complica los despliegues y el `strictPort`. |
| Importar `dividirTexto` por alias | Copiarlo | Evita divergencia de límites y respeta la regla de no duplicar. |
| Clave en `sessionStorage` | Memoria / `localStorage` / bundle | Ver tabla anterior: reanudación vs. exposición. |
| Navegación por estado | `react-router` | Cuatro pantallas, sin deep links; menos dependencias. |
| Lógica de carga fuera de React (reducer + orquestador) | `useEffect` con pasos sueltos | Permite tests sin DOM y evita estados imposibles. |
| Sin librería de UI | Tailwind/MUI/Ant | Dependencias y bundle innecesarios; el taller no las evalúa. |
| Refrescar desde el servidor tras mutar | Actualización optimista local | `meta.version` y transiciones `409` hacen que la fuente de verdad sea el backend. |
| Reintento solo en errores transitorios | Reintentar todo | Un `413`/`422` no se arregla reintentando; `crearLibro` podría duplicar. |
| N+1 de fragmentos al abrir tarjeta | Endpoint nuevo con conteo | No se toca el backend en esta spec. |

---

## Riesgos

| Riesgo | Impacto | Mitigación |
|---|---|---|
| Vite bloquea el import fuera del root | La app no compila | `server.fs.allow: [".."]` + verificación en T1; alternativa `shared/` documentada. |
| XSS vía contenido del libro | Robo de la clave en `sessionStorage` | Render como texto, sin HTML; clave por pestaña; botón "Olvidar clave". |
| Archivo enorme en memoria (`.txt` de varios MB) | Pestaña lenta o bloqueada | Límite de tamaño de archivo en la UI con aviso; división eficiente ya existente. |
| Parte supera `MAX_PARTE_CHARS` (150.000) | `413` a mitad de carga | Límite de transporte de 100.000 con margen; mensaje claro y pausa. |
| Carga interrumpida y `cargaId` perdido | No se puede reanudar | Conservar `cargaId` en `sessionStorage` junto con la clave; `GET /cargas/{id}` informa lo recibido. |
| Doble clic en "Iniciar" crea dos libros | Libros duplicados en borrador | Botón deshabilitado durante `creando`/`enviando`; guardia en el reducer. |
| Backend caído o CORS mal configurado | La app no opera | Mensaje de error de red; `CORS_ORIGINS` ya incluye 5174; verificación manual. |
| `crypto.subtle` no disponible | No se puede finalizar | Solo ocurre fuera de contexto seguro; localhost lo cumple; mensaje claro si falta. |
| El resumen no se puede editar al publicar | Brecha con 6.1.4 | Documentada; requiere endpoint nuevo fuera de esta spec. |

---

## Pruebas

### Automáticas (sin red, sin navegador, `node --test`)

| Archivo | Qué demuestra |
|---|---|
| `test/api.test.js` | URL y método por operación; `X-Admin-Key` presente/ausente; parseo de respuestas; `ErrorAPI` por `401/404/409/413/422`; `401` sin clave no llama a `fetch`. |
| `test/archivo.test.js` | C1: nombre, tamaño legible, total de partes (con `dividirTexto` real), aviso por BOM/`�`, rechazo de extensión no `.txt`; `join` idéntico al original. |
| `test/maquinaCarga.test.js` | C2: transiciones válidas, invariantes de progreso, pausa conserva lo enviado, reanudar solo pendientes, `completado` solo tras finalizar. |
| `test/ejecutarCarga.test.js` | C2: orden de llamadas; reintento con espera creciente (doble `esperar`); no reintenta `413`; no reenvía partes recibidas al reanudar; hash correcto antes de finalizar; `crearLibro` una sola vez. |
| `test/token.test.js` | C5: guardar/leer/olvidar en un `sessionStorage` falso; nunca usa `localStorage`; no registra la clave. |

Comandos:

```bash
npm --prefix backoffice install
npm --prefix backoffice test        # node --test
npm --prefix backoffice run build   # verifica que Vite compila con el alias
npm --prefix backoffice run dev     # http://localhost:5174
```

### Manuales (por criterio, con backend y Mongo reales)

| Criterio | Recorrido |
|---|---|
| C1 | Elegir un `.txt` real, uno con `�` y uno `.pdf`; verificar nombre, tamaño, partes y avisos. |
| C2 | Subir un `.txt` > límite; cortar la red a mitad; recargar; reanudar; finalizar; comprobar fragmentos en el borrador y que no hay duplicados. |
| C3 | Abrir un libro, editar título/tags/metadata de un fragmento, guardar, recargar y comprobar persistencia y "sugerido/revisado". |
| C4 | Publicar, despublicar y eliminar un libro de prueba; verificar `409` al publicar dos veces y al publicar sin fragmentos; cancelar una confirmación. |
| C5 | Abrir sin clave, con clave incorrecta y con la correcta; comprobar mensaje y que la clave no aparece en el bundle (`dist/`) ni en consola. |

### No se prueba automáticamente

- Render de componentes React (se valida en el recorrido manual del taller).
- Integración real con Mongo (cubierta por las especificaciones 01–03).

---

## Notas de entrega

- Se agrega `backoffice/.env.example` con `VITE_API_URL` (sin secretos) y se documenta el arranque en `README.md` (tarea de cierre).
- No se modifican `frontend/`, el backend, `server.py` ni `CLAUDE.md` en esta parte; si la implementación revela una decisión no obvia, se propone el agregado a `CLAUDE.md` para aprobación.
- **Numeración:** el PDF sugiere `03-backoffice`, pero el repositorio ya usa `03-endpoints-backend`. Esta spec se numera `04-backoffice` por pedido del docente; el catálogo del usuario y el MCP multi-libro quedan como `05` y `06`, respectivamente.
- La cantidad de fragmentos por libro en la lista se obtiene con el detalle admin (N+1) porque el contrato no la incluye; se documenta como limitación aceptada.
