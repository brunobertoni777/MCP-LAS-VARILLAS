# Spec 04 — Backoffice: carga, revisión y publicación
# Taller MCP 3 · Las Varillas Digital

**Estado:** BORRADOR — para revisión y clarificación
**Criterios cubiertos:** C1 · C2 · C3 · C4 · C5
**Precondición:** `specs/01-mongodb`, `specs/02-carga-por-partes` y `specs/03-endpoints-backend` verificadas y aprobadas.
**Postcondición:** Segunda aplicación React (`backoffice/`, puerto 5174) que permite cargar un `.txt` por partes, reanudar la carga, revisar y editar fragmentos, y publicar, despublicar o eliminar libros usando las rutas administrativas ya implementadas.

> Los criterios C1–C5 son los de la sección 16.3 del PDF del taller, adaptados al estado real del repositorio. Su redacción sigue el formato Dado/Cuando/Entonces y describe **QUÉ** debe poder hacer el operador y **cómo se comprueba**, no cómo se programa.

---

## Objetivo

Dar al operador una interfaz visual para todo el ciclo editorial que hoy solo existe por HTTP: subir un libro en `.txt` (dividido y enviado en partes), ver el progreso, reanudar una carga cortada, revisar los fragmentos generados (título, tags, metadata, estado de revisión) y cambiar el estado del libro (publicar, despublicar, eliminar).

La aplicación consume exclusivamente los endpoints `/api/admin/*` de `specs/03-endpoints-backend`; **no** agrega lógica de negocio nueva al backend ni una tercera fuente de verdad. El navegador solo divide el archivo para el transporte y calcula el hash SHA-256 del texto completo; la fragmentación semántica sigue siendo del backend.

---

## Estado actual y brecha

| Área | Ya existe | Falta en esta parte |
|---|---|---|
| Backend de carga | `POST /api/admin/libros`, `PUT /api/admin/cargas/{carga_id}/partes/{n}`, `GET /api/admin/cargas/{carga_id}`, `POST /api/admin/cargas/{carga_id}/finalizar` (`routers/admin.py`) | Nada: se consume tal cual |
| Backend editorial | Listado/detalle admin, `PATCH /api/admin/fragmentos/{fragmento_id}`, publicar, despublicar, `DELETE` (`routers/admin.py:86-233`) | Nada: se consume tal cual |
| CORS | `CORS_ORIGINS` incluye `http://localhost:5174` (`config.py:30-33`, `.env.example:25`) | Nada: ya está preparado |
| Límite de parte | Front propuesto ~100.000 caracteres; tope del servidor `MAX_PARTE_CHARS = 150000` (`config.py:42`), responde `413` | Respetar ambos límites desde la UI |
| App Backoffice | **No existe** directorio `backoffice/` | Toda la aplicación React (pantallas, API, hooks) |
| Utilidad de división | `frontend/src/utils/dividirTexto.js` (función pura, con tests) | Reutilizarla sin duplicarla |
| Autenticación de UI | `X-Admin-Key` exigido por el backend (`auth.py`) | Pantalla/flujo para ingresar la clave y manejarla en el cliente |

**Observación:** `frontend/` hoy contiene únicamente `package.json` (solo script de test), `src/utils/dividirTexto.js` y su test. No es todavía una app React. Esta spec **no** la modifica ni la convierte en app: solo reutiliza su utilidad pura.

---

## Historias de usuario

- **Como curador**, quiero ver todos los libros con su estado, cantidad de fragmentos y fecha, para saber qué está pendiente y retomar cargas.
- **Como curador**, quiero seleccionar un `.txt`, ver su nombre, tamaño y en cuántas partes se enviará, para decidir si la carga es razonable antes de empezar.
- **Como curador**, quiero ver el progreso del envío por partes y poder reanudar tras un corte, para no volver a subir un libro completo.
- **Como curador**, quiero revisar los fragmentos generados y ajustar título, tags y metadata, para dejar el libro listo antes de publicarlo.
- **Como curador**, quiero distinguir las sugerencias automáticas de lo que ya revisé, para saber qué falta controlar.
- **Como administrador**, quiero publicar, despublicar y eliminar libros con confirmación, para controlar el catálogo público sin tocar la base.
- **Como operador**, quiero que sin una clave válida la aplicación no me deje operar y me lo diga claramente, para evitar acciones a medias y no exponer la clave en el código.

---

## Alcance funcional

Las cuatro pantallas de la sección 6.1 del taller, sin agregar alcance:

| # | Pantalla | Qué muestra / permite | Criterios |
|---|---|---|---|
| 1 | **Libros** | Lista de todos los libros (borradores y publicados) con estado, cantidad de fragmentos y fecha. Permite abrir uno para revisarlo, publicarlo, despublicarlo o eliminarlo. | C3, C4 |
| 2 | **Nuevo libro** | Formulario con título, autor, año, tipo de fuente y resumen opcional + selector de `.txt`. Muestra vista previa (nombre, tamaño, cantidad de partes, aviso de codificación), barra de progreso del envío y opción de reanudar. | C1, C2 |
| 3 | **Revisión** | Fragmentos del libro con texto, título, sección, tags (agregar/quitar), metadata editable y marca "sugerido / revisado". Guarda cada cambio. | C3 |
| 4 | **Publicar** | Confirmación de publicación, edición del resumen del libro y transición de estado. | C4 |

---

## Criterios de aceptación (C1 a C5)

### C1 — Vista previa del archivo antes de cargar

**Dado** que el operador está en la pantalla "Nuevo libro" y elige un archivo `.txt` válido,
**cuando** la aplicación lo lee localmente (sin enviarlo todavía),
**entonces** muestra:
1. el **nombre** del archivo,
2. su **tamaño** legible (bytes/KB/MB),
3. la **cantidad de partes** en que se dividirá según el límite de transporte vigente,
4. un **aviso visible** si el contenido parece mal codificado (BOM o carácter de reemplazo `�`),
5. y un mensaje de error claro si el archivo no es `.txt` o no se puede leer.

La concatenación de las partes que se enviarán debe ser idéntica al texto leído; la vista previa no altera el contenido.

**Se comprueba con:** test de la lógica de análisis de archivo (sin navegador) + recorrido manual con un `.txt` real, uno con `�` y uno con extensión no permitida.

---

### C2 — Envío por partes con progreso, reintento y reanudación

**Dado** un libro creado en estado `borrador` con un `carga_id`,
**cuando** el operador inicia el envío,
**entonces**:
1. ve el progreso real como **partes enviadas / total** y el estado de cada etapa (creando, enviando, finalizando);
2. si una parte falla por un error transitorio, la aplicación **reintenta** automáticamente con una espera creciente y, si sigue fallando, deja el envío en pausa con un mensaje que indica qué parte falló;
3. puede **reanudar** la carga: al consultar el estado, solo se envían las partes que faltan (las ya recibidas no se reenvían);
4. al finalizar, se envía el **hash SHA-256 del texto completo**, el backend responde con la cantidad de fragmentos creados y la aplicación muestra el resultado;
5. si el backend responde `413` (parte demasiado grande), `400` (hash o partes) o `409` (hash duplicado), se muestra el mensaje correspondiente y no se da la carga por exitosa.

Reenviar una parte no debe duplicar contenido al finalizar (garantía del backend, verificada desde la UI).

**Se comprueba con:** test de la máquina de estados de carga con dobles (API, espera, hash) + recorrido manual: cortar la red a mitad, recargar, reanudar y finalizar.

---

### C3 — Revisión y edición de fragmentos

**Dado** un libro guardado, visible en la lista,
**cuando** el operador lo abre para revisarlo,
**entonces**:
1. ve sus datos y la lista de fragmentos ordenada, cada uno con su texto, título, sección, tags, metadata y estado de revisión;
2. puede editar **título**, **tags** (agregar y quitar) y **metadata** de un fragmento y **guardar** el cambio;
3. el guardado se refleja de inmediato (el fragmento muestra los valores guardados) y se distingue claramente **"sugerido"** (`tagueo.revisado = false`) de **"revisado"** (`tagueo.revisado = true`);
4. si el guardado falla (`404`, `422`, `401`), se muestra el error y el fragmento conserva los valores previos;
5. al marcar un fragmento como revisado, ese estado se conserva al volver a abrirlo.

El texto del fragmento se muestra como **texto**, nunca como HTML interpretado.

**Se comprueba con:** test del armado del cuerpo de PATCH (sin navegador) + recorrido manual editando tags y metadata de un fragmento real y reabriendo el libro.

---

### C4 — Publicar, despublicar y eliminar

**Dado** un libro visible en la lista,
**cuando** el operador elige una acción de estado,
**entonces**:
1. **Publicar**: pide confirmación, permite editar el resumen del libro y, al confirmar, el libro pasa a `publicado` y la lista lo refleja;
2. **Despublicar**: pide confirmación y, al confirmar, el libro pasa a `borrador` y deja de estar publicado;
3. **Eliminar**: pide **confirmación explícita** (advirtiendo que borra el libro y todos sus fragmentos) y, al confirmar, el libro desaparece de la lista;
4. si el backend rechaza la operación (`409` por transición inválida o por publicar sin fragmentos, `404` por libro inexistente, `401` por clave inválida), se muestra el motivo y la lista no cambia;
5. la confirmación puede cancelarse sin efectos.

**Se comprueba con:** test de las funciones de acción de la capa de API (estado y errores con `fetch` falso) + recorrido manual de publicar, despublicar y eliminar un libro de prueba.

---

### C5 — Acceso sin clave válida

**Dado** que el operador no ingresó una clave o ingresó una incorrecta,
**cuando** intenta listar, cargar, editar o cambiar el estado de un libro,
**entonces**:
1. no puede completar la operación;
2. ve un **mensaje claro** que indica que falta la clave o que es inválida, y la aplicación ofrece volver a ingresarla;
3. la clave **no** está escrita en el código fuente, ni en el bundle, ni en las respuestas del backend ni en los logs del cliente;
4. al corregir la clave, la operación puede reintentarse sin recargar toda la aplicación.

**Se comprueba con:** test de la capa de API ante `401` + recorrido manual: entrar sin clave, con clave incorrecta y con la clave correcta.

---

## Contrato que usa

Todas las rutas son las reales de `specs/03-endpoints-backend`; no se inventan nombres ni se anidan las de fragmentos. Todas las de `/api/admin/*` requieren `X-Admin-Key`.

### Carga (Parte 02)

| Método y ruta | Request | Response OK | Errores relevantes |
|---|---|---|---|
| `POST /api/admin/libros` | `LibroIn`: `titulo`, `autor`, `anio`, `fuente_tipo`, `slug?`, `resumen?`, `temas?` | `201` `{libro_id, slug, carga_id}` | `401`, `422` |
| `PUT /api/admin/cargas/{carga_id}/partes/{n}` | `{total, texto}` | `200` `{ok, parte, recibidas, total}` | `400`, `401`, `404`, `413`, `500` |
| `GET /api/admin/cargas/{carga_id}` | — | `200` `{carga_id, total_partes, partes_recibidas}` | `401`, `404` |
| `POST /api/admin/cargas/{carga_id}/finalizar` | `{hash_sha256}` | `200` `{ok, libro_id, slug, fragmentos_creados}` | `400`, `401`, `404`, `409`, `500` |

### Gestión editorial (Parte 03)

| Método y ruta | Request | Response OK | Errores relevantes |
|---|---|---|---|
| `GET /api/admin/libros` | — | `200` `[LibroAdminOut]` (incluye `hash_texto`; orden `creado` desc, `slug` asc) | `401` |
| `GET /api/admin/libros/{slug}` | — | `200` `{libro, fragmentos}` (fragmentos por `orden` asc) | `401`, `404` |
| `PATCH /api/admin/fragmentos/{fragmento_id}` | `FragmentoIn` parcial: `titulo`, `seccion`, `contenido`, `tags`, `metadata`, `tagueo` | `200` `{fragmento, version}` | `401`, `404`, `422` |
| `POST /api/admin/libros/{slug}/publicar` | — | `200` `{ok, slug, estado: "publicado", version}` | `401`, `404`, `409` |
| `POST /api/admin/libros/{slug}/despublicar` | — | `200` `{ok, slug, estado: "borrador", version}` | `401`, `404`, `409` |
| `DELETE /api/admin/libros/{slug}` | — | `200` `{ok, slug, version}` | `401`, `404` |

### Campos que la UI muestra o edita

- **Libro:** `id`, `slug`, `titulo`, `autor`, `anio`, `fuente_tipo`, `estado`, `resumen`, `temas`, `creado`, `hash_texto` (solo admin).
- **Fragmento:** `id`, `libro_slug`, `orden`, `seccion`, `titulo`, `contenido`, `tags`, `metadata`, `tagueo.origen`, `tagueo.revisado`.
- **`metadata`:** objeto libre; la UI debe poder mostrarlo y editarlo sin perder su forma (los campos los define cada corpus).
- **`tags`:** la UI envía la lista tal como la escribe el operador; el backend la normaliza (minúsculas, sin diacríticos, sin duplicados) y devuelve la lista normalizada, que es la que se muestra después de guardar.
- **`tagueo`:** enviar `{"revisado": true|false}` cambia solo ese campo; enviar `tags` fuerza `tagueo.origen = "manual"` en el backend.

---

## Reglas de presentación y datos

- **Render seguro:** todo texto de libro o fragmento se muestra como texto plano; nunca se inyecta HTML.
- **Errores legibles:** cada error de la API se traduce a un mensaje en español con la acción que falló; los `401` piden clave; los `409` explican el conflicto; los `413` indican que la parte excede el máximo del servidor.
- **Sin secretos:** la clave no aparece en el repositorio, ni en `console.log`, ni en mensajes de error visibles más allá de indicar que es inválida.
- **Sin estados inventados:** lo que la UI muestra como estado de un libro es exactamente lo que devolvió el backend; tras cada acción se refresca desde el servidor (no se “adivina” el nuevo estado).
- **Un solo origen de configuración:** la URL base del backend se toma de una variable de entorno de Vite (por ejemplo `VITE_API_URL`) con valor por defecto `http://127.0.0.1:8000`; no se reparte la URL por componentes.
- **Idempotencia de reanudación:** la UI consulta las partes recibidas antes de reenviar; no reenvía partes que el servidor ya tiene.
- **Sin recarga completa:** tras publicar/despublicar/eliminar o guardar un fragmento, la pantalla se actualiza sin recargar la aplicación entera.

---

## Fuera de alcance

- Login real con usuarios, roles o sesiones; solo se usa la clave de administración existente.
- Unir o dividir fragmentos manualmente (la solución de referencia del taller no lo incluye).
- Editar el texto completo de un fragmento más allá de lo que permite el `PATCH` existente (título, sección, contenido, tags, metadata, tagueo).
- Paginación, búsqueda o filtros de libros o fragmentos; el corpus es pequeño.
- Edición de `slug`, `id`, `orden` o `hash_texto` desde la UI.
- Cancelar o eliminar una sesión de carga en tránsito (el backend tampoco lo expone).
- Carga de imágenes, portadas u otros formatos que no sean `.txt`.
- App del usuario/lector (spec posterior) y servidor MCP multi-libro.
- Cambios en el backend, en `server.py` o en `frontend/`.
- Pruebas end-to-end con navegador real automatizado.

---

## Preguntas abiertas

- [ ] **[NECESITA ACLARACIÓN]** ¿La clave debe sobrevivir a una recarga de la página? — **Supuesto:** sí, mientras dure la pestaña, para permitir reanudar una carga cortada. El `plan.md` compara las alternativas y elige.
- [ ] **[NECESITA ACLARACIÓN]** ¿Qué pasa si se cierra la pestaña en medio de una carga? — **Supuesto:** la sesión de carga queda en el backend y puede reanudarse desde la pantalla "Nuevo libro" si el operador conserva el `carga_id`; la UI no promete recuperación automática tras cerrar la pestaña.
- [ ] **[NECESITA ACLARACIÓN]** ¿Quién escribe el resumen del libro? — **Supuesto:** el operador lo completa o corrige en la pantalla de publicación (y opcionalmente al crear el libro).
- [ ] **[NECESITA ACLARACIÓN]** ¿Se permite editar fragmentos de un libro ya publicado? — **Supuesto:** sí, como permite el backend; la UI advierte que el cambio incrementa `meta.version` y afecta al catálogo público.
- [ ] **[NECESITA ACLARACIÓN]** ¿Cómo se edita `metadata` (objeto libre)? — **Supuesto:** como pares clave/valor o JSON validado; nunca se descartan campos no editados.
- [ ] **[NECESITA ACLARACIÓN]** ¿Qué se hace con libros con muchísimos fragmentos? — **Supuesto:** se listan todos; sin paginación en esta parte.
- [ ] **[NECESITA ACLARACIÓN]** ¿El límite de transporte del front sigue en ~100.000 caracteres? — **Supuesto:** sí, por debajo del tope de 150.000 del servidor (margen para evitar `413`).
- [ ] **[NECESITA ACLARACIÓN]** ¿La clave se comparte por otro canal fuera de la app? — **Supuesto:** el operador la recibe por el canal definido por el docente; la app solo la solicita.

---

## Decisiones propuestas a confirmar

| # | Decisión propuesta | Alternativa descartada |
|---|---|---|
| 1 | App separada en `backoffice/` (Vite + React, puerto 5174, `strictPort`) | Reutilizar `frontend/` y montar dos apps en un mismo proyecto |
| 2 | Reutilizar `frontend/src/utils/dividirTexto.js` por importación directa (alias de Vite) | Copiar la función o moverla a un paquete compartido en esta parte |
| 3 | Clave en `sessionStorage` (ver `plan.md`) | Solo en memoria; clave en `localStorage`; clave en el código |
| 4 | Navegación por estado interno (sin router) | Agregar `react-router` para cuatro pantallas |
| 5 | Acciones de estado con confirmación en la propia UI (`window.confirm` o modal) | Publicar/despublicar sin confirmación; eliminar sin confirmación |
| 6 | Refrescar desde el servidor después de cada mutación | Actualizar la lista localmente “a ojo” |
| 7 | Sin librería de UI ni de estilos externa | Agregar un framework de componentes en esta parte |

---

## Trazabilidad

| Criterio | Historia de usuario | Pantalla |
|---|---|---|
| C1 | Seleccionar `.txt` y ver vista previa | Nuevo libro |
| C2 | Progreso, reintento y reanudación | Nuevo libro |
| C3 | Revisar y editar fragmentos | Revisión |
| C4 | Publicar, despublicar, eliminar | Libros / Publicar |
| C5 | Acceso con clave válida | Global |

Los estados de verificación (`Cumple`, `Parcial`, `Falta`, `Sin verificar`) se registrarán en `specs/04-backoffice/verificacion.md` cuando se implemente, con evidencia `archivo:línea` o salida de comando.
