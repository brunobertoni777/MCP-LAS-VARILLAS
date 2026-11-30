# tasks.md — Parte 04: Backoffice (carga, revisión y publicación)
# Taller MCP 3 · Las Varillas Digital

**Derivado de:** `specs/04-backoffice/spec.md` y `specs/04-backoffice/plan.md`
**Estado:** EN CURSO — T1–T10 completadas; T11 en curso (recorrido manual pendiente de MongoDB)

> Convención de estado: `[ ]` pendiente · `[~]` en curso · `[x]` hecho · `[!]` bloqueado
>
> Ciclo obligatorio por tarea: **Rojo** (test que falla) → **Verde** (implementación mínima) → **Refactor** (sin cambiar comportamiento).
> Cada tarea deja la app compilando y su suite en verde antes de pasar a la siguiente.
> Orden fijado: **primero la capa de acceso a la API y las funciones puras; después el hook de envío; al final las pantallas.** Ningún componente visual se escribe antes de que exista la lógica que va a consumir.

---

## Dependencias entre tareas

```
T1 ─┬─> T2 ─┬─> T3
    │       ├─> T4 ─┐
    │       └─> T5 ─┼─> T6 ─> T7
    │               │
    └───────────────┴─> T8 ─> T9 ─> T10 ─> T11
```

T1 es imprescindible para todo. T2 (API) y T5 (máquina de estados) pueden hacerse en paralelo después de T1; T6 depende de ambos y de T4.

---

## T1 — Andamiaje Vite + React en `backoffice/` con el alias compartido

**Estado:** `[x]`
**Cubre:** precondición técnica de C1–C5 (no criterio funcional propio)
**Archivos:** `backoffice/package.json`, `backoffice/vite.config.js`, `backoffice/index.html`, `backoffice/src/main.jsx`, `backoffice/src/App.jsx`, `backoffice/.env.example`, `backoffice/test/andamiaje.test.js`

### Rojo

- [x] Crear `backoffice/test/andamiaje.test.js` que importe `dividirTexto` con la ruta relativa que usará la app (`../../frontend/src/utils/dividirTexto.js` o el alias `#compartido/...`) y verifique que divide un texto de 250.000 caracteres en 3 partes cuyo `join("")` es el original.
- [x] Ejecutar `npm --prefix backoffice test` y confirmar el rojo (no existe `package.json` ni la config).

### Verde

- [x] Crear `backoffice/package.json` con `"type": "module"`, scripts `dev`, `build`, `preview`, `test` (`node --test`), y dependencias mínimas: `react`, `react-dom`, `vite`, `@vitejs/plugin-react`.
- [x] Crear `backoffice/vite.config.js`: `plugins: [react()]`, `server: { port: 5174, strictPort: true, fs: { allow: [".."] } }`, alias `@compartido` → `../frontend/src` (o `imports` `#compartido/*` en `package.json`; elegir **una** forma y documentarla en el propio archivo).
- [x] Crear `index.html`, `src/main.jsx` (monta React en `#root`) y `src/App.jsx` mínimo que renderice "Backoffice — Las Varillas".
- [x] Crear `backoffice/.env.example` con `VITE_API_URL=http://127.0.0.1:8000` (sin secretos).
- [x] Ejecutar `npm --prefix backoffice install` y `npm --prefix backoffice test` hasta verde.

### Refactor

- [x] Verificar que `npm --prefix backoffice run build` compila con el import externo.
- [x] Confirmar que `npm --prefix backoffice run dev` sirve en `http://localhost:5174` y **falla** si el puerto está ocupado (`strictPort`).
- [x] Confirmar que no se modificó nada dentro de `frontend/`.

### Criterio de aceptación

- [x] `backoffice` arranca en 5174 con `strictPort` y compila.
- [x] La utilidad `dividirTexto` se importa sin copiarse y sus tests pasan desde `backoffice/test/`.

---

## T2 — Capa de acceso a la API (un solo módulo)

**Estado:** `[x]`
**Cubre:** base de C2, C3, C4 y C5 (errores y autenticación)
**Archivos:** `backoffice/src/config.js`, `backoffice/src/api/errorApi.js`, `backoffice/src/api/cliente.js`, `backoffice/test/api.test.js`

### Rojo

- [x] Crear `backoffice/test/api.test.js` con un `fetch` falso que registre `url`, `method`, `headers` y `body`, y cubrir:
  - cada método usa el método HTTP y la ruta **exacta** de la spec 03, incluida `PATCH /api/admin/fragmentos/{fragmento_id}` y `PUT /api/admin/cargas/{carga_id}/partes/{n}`;
  - `X-Admin-Key` se envía cuando hay clave y **no** se llama a `fetch` cuando no la hay (lanza `ErrorAPI` 401);
  - `POST`/`PUT`/`PATCH` envían `Content-Type: application/json` y el cuerpo correcto;
  - `GET` `200` parsea el JSON; `204`/cuerpo vacío no rompe;
  - `401`, `404`, `409`, `413`, `422` y `500` producen `ErrorAPI` con `estado`, `codigo` y un mensaje en español;
  - un error de red (`fetch` rechaza) produce un mensaje de conexión, no un `TypeError` crudo;
  - la clave nunca aparece en el texto del error.
- [x] Ejecutar `npm --prefix backoffice test` y confirmar el rojo.

### Verde

- [x] Crear `src/config.js` con `API_URL` desde `import.meta.env.VITE_API_URL` y `LIMITE_PARTE = 100_000`.
- [x] Crear `src/api/errorApi.js` con la clase y el mapa de mensajes por código.
- [x] Crear `src/api/cliente.js` con la fábrica `crearClienteApi({ fetchImpl = fetch, obtenerClave, baseUrl })` y los 10 métodos del plan.
- [x] Ejecutar `npm --prefix backoffice test` hasta verde.

### Refactor

- [x] Revisar que no haya `fetch` fuera de este módulo (grep en `src/`).
- [x] Revisar nombres, docstrings en español y que no se loguee la clave.

### Criterio de aceptación

- [x] Todas las rutas de la spec 03 están encapsuladas y probadas con `fetch` falso, sin red.
- [x] Sin clave, la capa no dispara peticiones y devuelve un error claro.

---

## T3 — Clave de administración (`sessionStorage`) y pantalla de acceso

**Estado:** `[x]`
**Cubre:** C5
**Archivos:** `backoffice/src/token/proveedorToken.js`, `backoffice/src/pantallas/PantallaClave.jsx`, `backoffice/test/token.test.js`

### Rojo

- [x] Crear `backoffice/test/token.test.js` con un `sessionStorage` falso en memoria y cubrir:
  - guardar, leer y olvidar la clave;
  - se usa `sessionStorage`, nunca `localStorage` (el doble de `localStorage` debe quedar sin tocar);
  - leer sin clave devuelve `null`;
  - la clave no aparece en `console.log`/`console.error` durante guardar/leer/olvidar.
- [x] Ejecutar `npm --prefix backoffice test` y confirmar el rojo.

### Verde

- [x] Crear `src/token/proveedorToken.js` con `guardarClave`, `leerClave`, `olvidarClave` (clave de almacenamiento propia, por ejemplo `lasvarillas.adminKey`).
- [x] Crear `PantallaClave.jsx`: campo tipo `password`, botón ingresar, mensaje "La clave no es válida" tras `401`, botón "Olvidar clave" cuando ya hay una.
- [x] Conectar en `App.jsx`: si no hay clave, mostrar `PantallaClave` antes que cualquier otra pantalla.
- [x] Ejecutar `npm --prefix backoffice test` hasta verde.

### Refactor

- [x] Comprobar en el bundle (`npm run build`, buscar en `dist/`) que la clave real no está; solo el nombre de la variable de almacenamiento.
- [x] Revisar que los mensajes de error no incluyan la clave ingresada.

### Criterio de aceptación

- [x] Sin clave no se puede operar y se ve un mensaje claro (C5).
- [x] La clave vive solo en `sessionStorage` y se puede olvidar desde la UI.

---

## T4 — Análisis del archivo `.txt` y vista previa (C1)

**Estado:** `[x]`
**Cubre:** C1
**Archivos:** `backoffice/src/carga/archivo.js`, `backoffice/src/componentes/VistaPreviaArchivo.jsx`, `backoffice/test/archivo.test.js`

### Rojo

- [x] Crear `backoffice/test/archivo.test.js` cubriendo la función pura `analizarArchivo({ nombre, texto })`:
  - devuelve nombre, bytes, tamaño legible y `totalPartes` usando el `dividirTexto` compartido con `LIMITE_PARTE`;
  - `avisoCodificacion` es verdadero con BOM (`\uFEFF`) y con `\uFFFD` (`�`), falso con texto UTF-8 normal;
  - rechaza un nombre que no termina en `.txt` (error con mensaje en español);
  - texto vacío produce un error claro;
  - `texto` reconstruido desde las partes es idéntico al original (mismo criterio B1).
- [x] Ejecutar `npm --prefix backoffice test` y confirmar el rojo.

### Verde

- [x] Crear `src/carga/archivo.js` con la función pura y el formateo de tamaño (B/KB/MB).
- [x] Crear `VistaPreviaArchivo.jsx` presentacional: nombre, tamaño, partes y aviso visible.
- [x] Ejecutar `npm --prefix backoffice test` hasta verde.

### Refactor

- [x] Revisar que `archivo.js` no toque `File`, `FileReader` ni el DOM (la lectura del archivo se inyecta desde la pantalla en T7).
- [x] Casos límite: archivo de 1 carácter, texto sin saltos, texto con acentos.

### Criterio de aceptación

- [x] Elegir un `.txt` produce nombre, tamaño, cantidad de partes y aviso de codificación antes de enviar (C1).

---

## T5 — Máquina de estados de la carga (reducer puro)

**Estado:** `[x]`
**Cubre:** C2 (progreso, pausa y reanudación)
**Archivos:** `backoffice/src/carga/maquinaCarga.js`, `backoffice/test/maquinaCarga.test.js`

### Rojo

- [x] Crear `backoffice/test/maquinaCarga.test.js` cubriendo `estadoInicial` y `reductorCarga`:
  - `ARCHIVO_ANALIZADO` guarda archivo y `partes.total`;
  - `LIBRO_CREADO` guarda `slug` y `cargaId`;
  - `PARTE_ENVIADA` incrementa `enviadas` una sola vez aunque llegue dos veces la misma parte;
  - `PARTE_FALLIDA` registra la parte y sus intentos;
  - `ENVIO_PAUSADO` conserva el `cargaId` y las partes enviadas;
  - `REANUDAR` vuelve a `enviando` sin perder progreso;
  - `COMPLETADO` solo es válido desde `finalizando` y guarda `fragmentosCreados`;
  - invariantes: `enviadas <= total`, `enviadas` nunca decrece, no hay transición desde `completado`.
- [x] Ejecutar `npm --prefix backoffice test` y confirmar el rojo.

### Verde

- [x] Crear `src/carga/maquinaCarga.js` con `estadoInicial`, la tabla de transiciones y el reducer puro.
- [x] Ejecutar `npm --prefix backoffice test` hasta verde.

### Refactor

- [x] Extraer los selectores derivados (`porcentaje`, `partesPendientes`) como funciones puras y probarlos.
- [x] Comprobar que el reducer no muta el estado previo (test con `Object.freeze`).

### Criterio de aceptación

- [x] El progreso y la reanudación son una función pura del estado, testeada sin React y sin red (C2).

---

## T6 — Orquestador de carga: dividir, enviar, reintentar, reanudar, finalizar

**Estado:** `[x]`
**Cubre:** C2
**Archivos:** `backoffice/src/carga/ejecutarCarga.js`, `backoffice/src/carga/hash.js`, `backoffice/test/ejecutarCarga.test.js`

### Rojo

- [x] Crear `backoffice/test/ejecutarCarga.test.js` con dobles de `api`, `dividir`, `calcularHash` y `esperar` (inmediato, registrando los ms) y cubrir:
  - orden de llamadas: dividir → `crearLibro` → `subirParte` 1..N → hash → `finalizarCarga`;
  - progreso despachado después de cada parte;
  - error transitorio en una parte: reintenta con esperas crecientes (500/1000/2000 ms) y termina bien al tercer intento;
  - `413`/`400`/`422` **no** se reintentan: pausa con mensaje y no finaliza;
  - reanudación: `estadoCarga` devuelve `[1, 2]` de 4 y solo se envían 3 y 4;
  - fallo de red en `crearLibro`: no se reintenta y se reporta error;
  - el hash se calcula sobre el **texto completo**, no sobre las partes;
  - `finalizarCarga` recibe el hash en hexadecimal y el `cargaId` correcto.
- [x] Ejecutar `npm --prefix backoffice test` y confirmar el rojo.

### Verde

- [x] Crear `src/carga/ejecutarCarga.js` con las dependencias inyectadas y `maxIntentos = 3`.
- [x] Crear `src/carga/hash.js` con `crypto.subtle.digest("SHA-256", ...)` y salida hexadecimal.
- [x] Ejecutar `npm --prefix backoffice test` hasta verde.

### Refactor

- [x] Revisar que el orquestador no lea estado global ni `sessionStorage` directamente.
- [x] Confirmar que `esperar` es inyectable y que en producción usa `setTimeout`.

### Criterio de aceptación

- [x] Envío, reintento y reanudación probados sin navegador, sin red y sin Mongo (C2).

---

## T7 — Hook `useCargaLibro` y pantalla "Nuevo libro"

**Estado:** `[x]`
**Cubre:** C1, C2
**Archivos:** `backoffice/src/hooks/useCargaLibro.js`, `backoffice/src/pantallas/PantallaNuevoLibro.jsx`, `backoffice/src/componentes/BarraProgreso.jsx`

### Rojo

- [x] Crear `backoffice/test/useCargaLibro.test.js` (sin React) probando la fábrica de acciones que expone el hook con API/archivo falsos:
  - `analizarArchivo` despacha `ARCHIVO_ANALIZADO` y no envía nada;
  - `iniciar` crea el libro y envía las partes;
  - `reanudar` usa el `cargaId` guardado y completa solo lo pendiente;
  - una segunda llamada a `iniciar` mientras `creando`/`enviando` no crea otro libro.
- [x] Ejecutar `npm --prefix backoffice test` y confirmar el rojo.

### Verde

- [x] Crear `src/hooks/useCargaLibro.js` con `useReducer` + orquestador real (API, hash y `esperar` reales) y acciones `analizarArchivo`, `iniciar`, `reanudar`, `olvidar`.
- [x] Crear `PantallaNuevoLibro.jsx`: formulario (título, autor, año, tipo de fuente), selector `.txt`, `VistaPreviaArchivo`, `BarraProgreso` y botones "Iniciar"/"Reanudar" deshabilitados según la etapa.
- [x] Guardar `cargaId` en `sessionStorage` al crearlo, para poder reanudar tras recargar.
- [x] Ejecutar `npm --prefix backoffice test` hasta verde.

### Refactor

- [x] Revisar accesibilidad básica: etiquetas de los campos, `aria-live` en el progreso, foco visible.
- [x] Comprobar que la pantalla no llama a `fetch` ni a `dividirTexto` directamente.

### Criterio de aceptación

- [x] Se puede elegir un `.txt`, ver la vista previa, enviarlo por partes con progreso y reanudarlo (C1, C2).

---

## T8 — Pantalla "Libros" y navegación

**Estado:** `[x]`
**Cubre:** base de C3 y C4 (listado y selección)
**Archivos:** `backoffice/src/pantallas/PantallaLibros.jsx`, `backoffice/src/componentes/TarjetaLibro.jsx`, `backoffice/src/App.jsx`, `backoffice/test/pantallaLibros.test.js`

### Rojo

- [x] Crear `backoffice/test/pantallaLibros.test.js` probando la fábrica de estado/acciones de la pantalla con API falsa:
  - carga la lista al entrar (`listarLibros`);
  - muestra estado, fecha y slug de cada libro;
  - al abrir un libro pide `obtenerLibro(slug)` y guarda la cantidad de fragmentos;
  - un `401` pide volver a la clave;
  - una lista vacía muestra el estado "sin libros" (no un error).
- [x] Ejecutar `npm --prefix backoffice test` y confirmar el rojo.

### Verde

- [x] Crear `PantallaLibros.jsx` con estados de carga, error y vacío; `TarjetaLibro` con acciones visibles.
- [x] Conectar la navegación en `App.jsx` (`libros` → `revision`).
- [x] Incluir un botón "Nuevo libro" que lleve a la pantalla de T7.
- [x] Ejecutar `npm --prefix backoffice test` hasta verde.

### Refactor

- [x] Evitar el doble clic en una tarjeta (una sola carga de detalle).
- [x] Etiquetas legibles para lectores de pantalla en los botones de acción.

### Criterio de aceptación

- [x] Se ven todos los libros (borradores y publicados) y se puede abrir uno o crear uno nuevo.

---

## T9 — Pantalla "Revisión": edición de fragmentos (C3)

**Estado:** `[x]`
**Cubre:** C3
**Archivos:** `backoffice/src/revision/maquinaRevision.js`, `backoffice/src/revision/controladorRevision.js`, `backoffice/src/revision/metadata.js`, `backoffice/src/revision/useEditorFragmento.js`, `backoffice/src/pantallas/PantallaRevision.jsx`, `backoffice/src/componentes/EditorTags.jsx`, `backoffice/src/componentes/EditorMetadata.jsx`, `backoffice/test/revision.test.js`

### Rojo

- [x] Crear `backoffice/test/revision.test.js` probando el armado del PATCH y el estado del editor, sin React:
  - editar solo el título envía `{titulo}` y no otros campos;
  - agregar/quitar tags envía el array resultante;
  - editar metadata envía el objeto completo y conserva claves no tocadas;
  - marcar revisado envía `{tagueo: {revisado: true}}` y no reenvía tags;
  - un `422` conserva los valores previos y expone el mensaje;
  - la respuesta `{fragmento, version}` actualiza el fragmento mostrado;
  - "sugerido" se deriva de `tagueo.revisado === false` y "revisado" de `true`.
- [x] Ejecutar `npm --prefix backoffice test` y confirmar el rojo.

### Verde

- [x] Crear `src/revision/maquinaRevision.js` (estado puro, `construirPatch`, `etiquetaRevision`, `parsearValorJson`) y `src/revision/controladorRevision.js` (acciones y guardado con PATCH mínimo).
- [x] Crear `EditorTags.jsx` (agregar/quitar) y `EditorMetadata.jsx` (pares clave/valor con validación de JSON).
- [x] Crear `PantallaRevision.jsx`: detalle por `orden`, texto como texto plano, guardado por fragmento, marca sugerido/revisado.
- [x] Ejecutar `npm --prefix backoffice test` hasta verde (lógica de T9; la suite quedó en 97/97).

### Refactor

- [x] Confirmar que no hay `dangerouslySetInnerHTML` en `src/` (grep).
- [x] Revisar que un guardado en curso no permita doble envío.

### Criterio de aceptación

- [x] Editar título, tags y metadata se guarda y se distingue sugerido de revisado (C3).

---

## T10 — Publicar, despublicar y eliminar (C4)

**Estado:** `[x]`
**Cubre:** C4
**Archivos:** `backoffice/src/pantallas/PantallaPublicar.jsx`, `backoffice/src/pantallas/PantallaLibros.jsx`, `backoffice/src/libros/accionesLibro.js`, `backoffice/test/accionesLibro.test.js`

### Rojo

- [x] Crear `backoffice/test/accionesLibro.test.js` con API falsa:
  - publicar llama `publicar(slug)` y refresca la lista;
  - despublicar llama `despublicar(slug)` y refresca;
  - eliminar llama `eliminar(slug)` solo tras confirmar; cancelar no llama a la API;
  - `409` y `404` muestran el motivo y no alteran la lista;
  - la confirmación de eliminación menciona que se borran los fragmentos.
- [x] Ejecutar `npm --prefix backoffice test` y confirmar el rojo.

### Verde

- [x] Crear `PantallaPublicar.jsx` (confirmación + resumen del libro en modo lectura, con la limitación documentada: no hay endpoint para editar el resumen después de crear).
- [x] Conectar publicar/despublicar/eliminar en `PantallaLibros` con confirmación explícita.
- [x] Ejecutar `npm --prefix backoffice test` hasta verde.

### Refactor

- [x] Deshabilitar acciones mientras hay una petición en curso.
- [x] Refrescar siempre desde el servidor (`listarLibros`) después de una mutación exitosa.

### Criterio de aceptación

- [x] Publicar, despublicar y eliminar funcionan y eliminar pide confirmación (C4).

---

## T11 — Verificación C1–C5, build y cierre documental

**Estado:** `[~]` — documentación, tests y build listos; recorrido manual bloqueado por falta de MongoDB en el entorno
**Cubre:** C1, C2, C3, C4, C5
**Archivos:** `specs/04-backoffice/verificacion.md`, `README.md`

### Rojo

- [x] Escribir `specs/04-backoffice/verificacion.md` con una fila por criterio y estado `Sin verificar`; sin evidencia no se sube el estado.

### Verde

- [x] Ejecutar `npm --prefix backoffice test` y registrar cantidad de tests y resultado (97/97).
- [x] Ejecutar `npm --prefix backoffice run build` y registrar que compila.
- [ ] Ejecutar la matriz manual C1–C5 del `plan.md` con backend y Mongo reales y anotar evidencia (`pantalla`, `captura`, `salida`). **Bloqueado:** no hay MongoDB en `127.0.0.1:27017` ni `mongod`/Docker instalados en esta sesión.
- [x] Verificar con grep que no hay secretos, `localStorage` ni `dangerouslySetInnerHTML` en `backoffice/src/`.
- [x] Completar la tabla de verificación con `Cumple` / `Parcial` / `Falta` / `Sin verificar` y notas (manual queda `Sin verificar`).

### Refactor

- [x] Actualizar `README.md` con el arranque del backoffice (`npm --prefix backoffice install`, `run dev`, puerto 5174, `VITE_API_URL`).
- [x] Proponer (sin aplicar) las decisiones no obvias para `CLAUDE.md`: alias compartido, token en `sessionStorage`, navegación sin router, N+1 de fragmentos y falta de endpoint para editar el resumen.

### Criterio de aceptación

- [ ] C1–C5 tienen estado con evidencia; la app compila y todas las suites están en verde. **Pendiente:** solo falta el recorrido manual con Mongo real; la evidencia lógica y el build ya están registrados.
- [x] No se modificó `frontend/`, el backend, `server.py` ni `CLAUDE.md`.
