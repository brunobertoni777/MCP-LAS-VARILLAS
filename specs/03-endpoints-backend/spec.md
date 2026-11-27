# Spec 03 — Endpoints restantes del Backend (Admin + Catálogo Público)
# Taller MCP 3 · Las Varillas Digital

**Estado:** BORRADOR — para revisión y clarificación  
**Criterios cubiertos:** C1 · C2 · C3 · C4 · C5 · C6 · C7 · C8 · C9 · C10 · C11 · C12 · C13 · C14 · C15  
**Precondición:** `specs/01-mongodb` y `specs/02-carga-por-partes` verificadas y aprobadas.  
**Postcondición:** Backend con gestión editorial completa desde el backoffice y catálogo público de solo lectura, listo para iniciar los frontends.

---

## Objetivo

Completar la capa HTTP del backend antes de construir los frontends. La Parte 02 dejó resuelta la creación de libros, la carga por partes, la reanudación, la finalización con SHA-256 y la ingesta de fragmentos. Falta exponer:

- el listado y el detalle administrativo de libros;
- la edición parcial de fragmentos;
- las transiciones de publicación/despublicación;
- la eliminación de libros y sus fragmentos;
- el catálogo público de solo lectura.

Todas las rutas administrativas siguen protegidas por `X-Admin-Key` (Criterio B8 de la Parte 02). Las rutas públicas no requieren autenticación y nunca exponen borradores ni `hash_texto`.

---

## Estado actual y brecha

| Área | Ya existe | Falta en esta parte |
|---|---|---|
| `routers/admin.py` | `POST /api/admin/libros`, `PUT /api/admin/cargas/{carga_id}/partes/{n}`, `GET /api/admin/cargas/{carga_id}`, `POST /api/admin/cargas/{carga_id}/finalizar` | Listado admin, detalle admin, PATCH de fragmentos, publicar, despublicar y DELETE de libro |
| `routers/publico.py` | No existe | `GET /api/libros` y `GET /api/libros/{slug}` |
| `repositories/base.py` | Libros, fragmentos, tags, meta y cargas | `listar_libros(estado=None)` y `actualizar_fragmento(id, campos)` |
| `repositories/fake.py` | Implementación completa del protocolo actual | Los dos métodos nuevos y la delegación de `listar_libros_publicados` |
| `repositories/mongo.py` | Implementación completa del protocolo actual | Los dos métodos nuevos, la delegación de `listar_libros_publicados` y la normalización de `_id` a `str` en las lecturas de libros |
| `models/` | `LibroIn/Out/DB`, `FragmentoIn/Out/DB`, `TagueoInfo`, modelos de carga | `LibroAdminOut`, `TagueoPatch`, validadores de PATCH y modelos de respuesta |
| `main.py` | Monta el router admin, CORS, lifespan, WebSocket y `/api/fundacion` | Montar el router público y compartir la dependencia `get_repo` |

### Observaciones de la auditoría

- `FragmentoIn` ya existe, pero hoy todos sus campos son opcionales sin validación de “al menos un campo” y sin `min_length` para `contenido`.
- `TagueoInfo.origen` es `str` (no `Literal`) para permitir estrategias de Tagger; se mantiene así.
- `eliminar_libro()` ya elimina los fragmentos asociados en ambos repositorios.
- `actualizar_libro()` y `incrementar_version()` ya existen; las transiciones de estado se pueden orquestar desde el router.
- `listar_libros_publicados()` ya existe, pero no garantiza orden determinístico.
- `MongoBookRepository.obtener_libro()` y `buscar_libro_por_hash()` asignan `doc["id"]` pero conservan `_id` como `ObjectId`; como `LibroDB.id` usa el alias `_id`, la validación de Pydantic falla con documentos reales de Mongo. Esta parte normaliza `_id` a `str` antes de validar.
- `LibroOut.id` usa el alias `_id`, por lo que FastAPI serializaría `_id` por defecto. El contrato público exige `id`; se agrega `serialization_alias="id"` sin cambiar la validación de documentos Mongo.
- `main.py` solo incluye `admin_router`; no hay router público.
- No se toca `server.py` (MCP) en esta parte. El versionado queda preparado para la futura integración MCP multi-libro.

---

## Historias de usuario

- **Como curador**, quiero ver todos los libros, incluidos los borradores, para retomar cargas y revisar el estado editorial.
- **Como curador**, quiero abrir el detalle de un libro con sus fragmentos ordenados para revisar la ingesta.
- **Como curador**, quiero editar el contenido, los tags, la metadata y el estado de revisión de un fragmento sin volver a cargar el libro completo.
- **Como administrador**, quiero publicar y despublicar libros para controlar qué ve el público.
- **Como administrador**, quiero eliminar un libro y todos sus fragmentos asociados para corregir cargas erróneas.
- **Como lector**, quiero consultar el catálogo público y el detalle de un libro publicado sin autenticarme.
- **Como agente/MCP**, quiero que `meta.version` cambie cuando cambie el catálogo público, para detectar la novedad sin reiniciar el proceso.

---

## Decisiones de contrato

Estas decisiones se proponen para aprobación antes de escribir tests:

1. **PATCH plano de fragmentos:** `PATCH /api/admin/fragmentos/{fragmento_id}`. El `id` del fragmento es único global y ya contiene el slug; no se anida bajo el libro.
2. **Modelo administrativo separado:** `LibroAdminOut` extiende `LibroOut` con `hash_texto`. El catálogo público usa `LibroOut` y nunca expone `hash_texto`.
3. **Transiciones explícitas:** publicar un libro ya publicado o despublicar un borrador responde `409 Conflict` y **no** incrementa `meta.version`. No se usan transiciones idempotentes silenciosas.
4. **Publicación con contenido:** no se puede publicar un libro sin al menos un fragmento (`409 Conflict`). Esto evita libros públicos vacíos sin bloquear el seed, que sí tiene fragmentos.
5. **Borrado versionado:** eliminar un libro publicado incrementa `meta.version`; eliminar un borrador no.
6. **PATCH versionado:** un PATCH que modifica realmente un fragmento de un libro publicado incrementa `meta.version` una sola vez. Un PATCH sobre un borrador, o un PATCH sin cambios reales, no incrementa.
7. **Orden determinístico:** los listados admin y público se ordenan por `creado` descendente y `slug` ascendente como desempate.
8. **Sin paginación ni filtros:** el corpus es pequeño; los listados devuelven todos los elementos. El filtrado por estado o texto queda para una parte posterior.
9. **404 público genérico:** un borrador y un slug inexistente responden `404` con el mismo `detail` (`"Libro no encontrado."`) para no filtrar la existencia de borradores.
10. **Sin transacciones multi-colección:** se actualiza el estado y luego se incrementa `meta.version`. Si el incremento falla, la excepción se propaga como `500` y se registra en el log; no se implementa rollback distribuido en esta parte.

---

## Criterios de aceptación (C1 a C15)

### C1 — Listado administrativo completo

Dado un corpus con al menos un libro en `borrador` y uno en `publicado`, cuando se ejecuta `GET /api/admin/libros` con `X-Admin-Key` válida, entonces responde `200` con un array que incluye ambos libros, cada uno con `id`, `slug`, `titulo`, `autor`, `anio`, `fuente_tipo`, `estado`, `resumen`, `temas`, `hash_texto` y `creado`, ordenados por `creado` descendente y `slug` ascendente. Sin clave o con clave inválida responde `401`.

### C2 — Detalle administrativo con fragmentos

Dado un libro existente con fragmentos, cuando se ejecuta `GET /api/admin/libros/{slug}` con `X-Admin-Key` válida, entonces responde `200` con `{"libro": LibroAdminOut, "fragmentos": [FragmentoOut, ...]}` y los fragmentos ordenados por `orden` ascendente. Si el slug no existe responde `404`. Sin clave responde `401`.

### C3 — PATCH de contenido y validaciones

Dado un fragmento existente, cuando se ejecuta `PATCH /api/admin/fragmentos/{fragmento_id}` con `X-Admin-Key` válida y body `{"contenido": "texto nuevo"}`, entonces responde `200` con `{"fragmento": FragmentoOut, "version": int}` y el contenido actualizado. Si el fragmento no existe responde `404`. Si el body está vacío, si `contenido` es `""` o si se envía un tipo inválido responde `422`. Sin clave responde `401`.

### C4 — PATCH de tags, metadata y tagueo

Dado un fragmento existente, cuando se ejecuta `PATCH /api/admin/fragmentos/{fragmento_id}` con:

- `tags`: se normalizan con `normalizar_tags()` (minúsculas, sin diacríticos, sin duplicados, ordenados) y se fuerza `tagueo.origen = "manual"`;
- `metadata`: reemplaza el diccionario completo si se envía, incluido `{}` para vaciarlo;
- `titulo` o `seccion`: permiten `""` para limpiar;
- `tagueo`: actualización parcial; `{"revisado": true}` cambia solo `revisado`, y `{"origen": "manual"}` cambia solo `origen`;
- al menos un campo editable debe estar presente; `{"tagueo": {}}` es inválido;

entonces responde `200` con el fragmento actualizado y los tags normalizados. Los campos no enviados no se modifican.

### C5 — meta.version en PATCH

Dado un fragmento de un libro publicado, cuando un PATCH modifica realmente al menos un campo, entonces `meta.version` se incrementa exactamente en `1` y la respuesta incluye el nuevo valor. Si el libro está en borrador, o si el PATCH no produce cambios reales, `meta.version` no cambia y la respuesta incluye el valor actual.

### C6 — Publicar libro

Dado un libro en `borrador` con al menos un fragmento, cuando se ejecuta `POST /api/admin/libros/{slug}/publicar` con `X-Admin-Key` válida, entonces responde `200` con `{"ok": true, "slug": str, "estado": "publicado", "version": int}`, el libro pasa a `publicado` y `meta.version` se incrementa exactamente en `1`. El libro aparece inmediatamente en `GET /api/libros`.

Si el libro ya estaba publicado responde `409` sin incrementar `meta.version`. Si no tiene fragmentos responde `409` sin incrementar. Si no existe responde `404`. Sin clave responde `401`.

### C7 — Despublicar libro

Dado un libro en `publicado`, cuando se ejecuta `POST /api/admin/libros/{slug}/despublicar` con `X-Admin-Key` válida, entonces responde `200` con `{"ok": true, "slug": str, "estado": "borrador", "version": int}`, el libro pasa a `borrador` y `meta.version` se incrementa exactamente en `1`. El libro deja de aparecer en `GET /api/libros` y su detalle público responde `404`.

Si el libro ya estaba en borrador responde `409` sin incrementar `meta.version`. Si no existe responde `404`. Sin clave responde `401`.

### C8 — Eliminar libro

Dado un libro existente con fragmentos, cuando se ejecuta `DELETE /api/admin/libros/{slug}` con `X-Admin-Key` válida, entonces responde `200` con `{"ok": true, "slug": str, "version": int}`, el libro y todos sus fragmentos se eliminan, y el detalle admin responde `404`. Si el libro estaba publicado, `meta.version` se incrementa exactamente en `1`; si estaba en borrador, no cambia. Si no existe responde `404`. Sin clave responde `401`.

### C9 — Catálogo público

Dado un corpus con libros publicados y borradores, cuando se ejecuta `GET /api/libros` sin `X-Admin-Key`, entonces responde `200` con un array de `LibroOut` que contiene únicamente libros con `estado: "publicado"`, ordenados por `creado` descendente y `slug` ascendente, sin `hash_texto`. Si no hay publicados responde `200` con `[]`.

### C10 — Detalle público

Dado un libro publicado, cuando se ejecuta `GET /api/libros/{slug}` sin `X-Admin-Key`, entonces responde `200` con `{"libro": LibroOut, "fragmentos": [FragmentoOut, ...]}`, sin `hash_texto` y con los fragmentos ordenados por `orden` ascendente. Si el libro está en borrador o no existe, responde `404` con el mismo `detail` genérico. No requiere autenticación.

### C11 — Frontera de autenticación

Todos los endpoints bajo `/api/admin/*` responden `401` antes de ejecutar lógica de negocio cuando falta `X-Admin-Key` o la clave es inválida. Ningún endpoint público (`GET /api/libros`, `GET /api/libros/{slug}`) exige `X-Admin-Key` ni responde `401` por su ausencia. La clave nunca se incluye en respuestas ni logs.

### C12 — Contrato de repositorio

El protocolo `BookRepository` incorpora:

```python
async def listar_libros(estado: str | None = None) -> list[LibroDB]
async def actualizar_fragmento(id: str, campos: dict) -> bool
```

`FakeBookRepository` y `MongoBookRepository` implementan ambos métodos. `actualizar_fragmento` normaliza tags si se proveen y devuelve `True` solo si el documento cambió realmente. Los tests de protocolo (`tests/test_protocolo.py`) pasan para ambas implementaciones. La lógica funcional se prueba en memoria con `FakeBookRepository` y con dobles de colección para Mongo; la integración con Mongo real queda fuera de la suite rápida y, si se agrega, se marca `@pytest.mark.integration`.

### C13 — Invariantes de meta.version

`meta.version` empieza en `0`, nunca decrece y se incrementa exactamente en `1` por cada operación exitosa que afecte el catálogo público, según la tabla de la sección “Reglas de meta.version”. Las operaciones inválidas, los no-ops y las modificaciones sobre borradores no lo incrementan.

### C14 — No regresión y tests rápidos

Los 136 tests existentes siguen pasando. Los tests nuevos usan `FakeBookRepository` y `TestClient`, no abren conexiones de red ni se conectan a MongoDB, y la suite completa termina en verde en menos de 5 segundos. Ningún test individual supera los 2 segundos. No se agregan secretos al repositorio.

### C15 — Lecturas Mongo compatibles con `_id` ObjectId

`MongoBookRepository.obtener_libro()`, `listar_libros()` y `buscar_libro_por_hash()` convierten `_id` a `str` antes de validar `LibroDB`, de modo que funcionan con documentos reales de Mongo sin exponer `ObjectId`. Se verifica con dobles de colección y cursor en memoria, sin conexión a MongoDB ni red. `listar_libros_publicados()` delega en `listar_libros("publicado")` y mantiene su contrato actual.

---

## Contratos HTTP

### Autenticación

| Tipo de ruta | Header requerido | Respuesta sin clave |
|---|---|---|
| `/api/admin/*` | `X-Admin-Key: <ADMIN_KEY>` | `401 Unauthorized` |
| `/api/libros`, `/api/libros/{slug}` | Ninguno | No aplica |

La validación se mantiene en `auth.py` (`validar_admin_key`) y se aplica a todo el router admin. El router público no tiene dependencia de autenticación.

### Modelos de contrato

| Modelo | Archivo propuesto | Campos |
|---|---|---|
| `LibroAdminOut` | `models/libro.py` | Todos los de `LibroOut` + `hash_texto: str \| None` |
| `LibroDetalleOut` | `models/respuestas.py` | `libro: LibroOut`, `fragmentos: list[FragmentoOut]` |
| `LibroDetalleAdminOut` | `models/respuestas.py` | `libro: LibroAdminOut`, `fragmentos: list[FragmentoOut]` |
| `TagueoPatch` | `models/fragmento.py` | `origen: str \| None`, `revisado: bool \| None` (al menos uno) |
| `FragmentoIn` | `models/fragmento.py` | `titulo`, `seccion`, `contenido`, `tags`, `metadata`, `tagueo` (todos opcionales; al menos uno) |
| `FragmentoEditadoOut` | `models/respuestas.py` | `fragmento: FragmentoOut`, `version: int` |
| `TransicionLibroOut` | `models/respuestas.py` | `ok: bool`, `slug: str`, `estado: Literal["borrador", "publicado"]`, `version: int` |
| `EliminarLibroOut` | `models/respuestas.py` | `ok: bool`, `slug: str`, `version: int` |

`FragmentoIn.contenido` debe usar `min_length=1` cuando se provee. `TagueoPatch.origen` debe ser no vacío cuando se provee. `FragmentoIn` y `TagueoPatch` deben rechazar objetos vacíos con `422`.

`LibroOut.id` conserva el alias de validación `_id` para documentos Mongo, pero declara `serialization_alias="id"` para que las respuestas HTTP usen `id` y nunca `_id`. `LibroAdminOut` hereda ese comportamiento.

### 1. `GET /api/admin/libros`

- **Auth:** admin.
- **Request:** sin body ni query params.
- **Response 200:** `[LibroAdminOut, ...]`.
- **Errores:** `401` sin clave o clave inválida.
- **Orden:** `creado` descendente, `slug` ascendente.
- **Notas:** incluye borradores y publicados; incluye `hash_texto`.

### 2. `GET /api/admin/libros/{slug}`

- **Auth:** admin.
- **Request:** path `slug`.
- **Response 200:** `LibroDetalleAdminOut`.
- **Errores:** `404` si el libro no existe; `401` sin clave.
- **Notas:** los fragmentos se ordenan por `orden` ascendente. Un borrador es visible para el admin.

### 3. `PATCH /api/admin/fragmentos/{fragmento_id}`

- **Auth:** admin.
- **Request body:** `FragmentoIn`.
- **Response 200:** `FragmentoEditadoOut`.
- **Errores:** `404` si el fragmento no existe o si su libro asociado no existe; `422` por body vacío, `contenido` vacío, `tagueo` vacío o tipos inválidos; `401` sin clave.
- **Semántica de campos:**

| Campo | Comportamiento |
|---|---|
| `titulo`, `seccion` | Reemplazan el valor; `""` limpia. |
| `contenido` | Reemplaza el valor; debe ser no vacío. |
| `tags` | Reemplaza la lista; se normaliza; `[]` limpia. Si se envía, `tagueo.origen` pasa a `"manual"`. |
| `metadata` | Reemplaza el diccionario completo; `{}` limpia. |
| `tagueo` | Merge parcial sobre el `TagueoInfo` actual; solo cambia los campos enviados. |
| Campos ausentes | No se modifican. |

- **Versionado:** ver C5 y la tabla de `meta.version`.

### 4. `POST /api/admin/libros/{slug}/publicar`

- **Auth:** admin.
- **Request:** sin body.
- **Response 200:** `TransicionLibroOut` con `estado: "publicado"`.
- **Errores:** `404` si no existe; `409` si ya está publicado; `409` si no tiene fragmentos; `401` sin clave.
- **Efecto:** `estado = "publicado"` y `meta.version += 1` solo en la transición exitosa.

### 5. `POST /api/admin/libros/{slug}/despublicar`

- **Auth:** admin.
- **Request:** sin body.
- **Response 200:** `TransicionLibroOut` con `estado: "borrador"`.
- **Errores:** `404` si no existe; `409` si ya está en borrador; `401` sin clave.
- **Efecto:** `estado = "borrador"` y `meta.version += 1` solo en la transición exitosa.

### 6. `DELETE /api/admin/libros/{slug}`

- **Auth:** admin.
- **Request:** sin body.
- **Response 200:** `EliminarLibroOut`.
- **Errores:** `404` si no existe; `401` sin clave.
- **Efecto:** elimina el libro y todos sus fragmentos. Si estaba publicado, `meta.version += 1`; si era borrador, no cambia.
- **Nota:** las sesiones de carga en tránsito asociadas no se eliminan en esta parte; se documenta como limitación conocida.

### 7. `GET /api/libros`

- **Auth:** pública.
- **Request:** sin body ni query params.
- **Response 200:** `[LibroOut, ...]`.
- **Errores:** no aplica `401`.
- **Notas:** solo publicados; sin `hash_texto`; orden `creado` descendente y `slug` ascendente; `[]` si no hay publicados.

### 8. `GET /api/libros/{slug}`

- **Auth:** pública.
- **Request:** path `slug`.
- **Response 200:** `LibroDetalleOut`.
- **Errores:** `404` si el libro está en borrador o no existe, con `detail: "Libro no encontrado."`.
- **Notas:** sin `hash_texto`; fragmentos ordenados por `orden`; no requiere `X-Admin-Key`.

---

## Reglas de meta.version

| Operación | ¿Incrementa? | Condición | Valor devuelto |
|---|---|---|---|
| `POST /api/admin/libros` | No | El libro nace en borrador | — |
| `POST /api/admin/cargas/{id}/finalizar` | No | El libro sigue en borrador | — |
| `POST .../publicar` | Sí, +1 | Transición `borrador → publicado` exitosa | Nuevo valor |
| `POST .../despublicar` | Sí, +1 | Transición `publicado → borrador` exitosa | Nuevo valor |
| `PATCH /api/admin/fragmentos/{id}` | Sí, +1 | Libro publicado y el fragmento cambió realmente | Nuevo valor |
| `PATCH /api/admin/fragmentos/{id}` | No | Libro en borrador o PATCH sin cambios reales | Valor actual |
| `DELETE /api/admin/libros/{slug}` | Sí, +1 | El libro eliminado estaba publicado | Nuevo valor |
| `DELETE /api/admin/libros/{slug}` | No | El libro eliminado estaba en borrador | Valor actual |
| Publicar ya publicado | No | Responde `409` | Valor actual |
| Despublicar ya en borrador | No | Responde `409` | Valor actual |
| Publicar sin fragmentos | No | Responde `409` | Valor actual |

`meta.version` se lee con `obtener_version()` y se incrementa con `incrementar_version()`. La operación de incremento es atómica (`$inc: 1` en Mongo). No se implementan transacciones multi-colección en esta parte.

---

## Validaciones y normalización

- **Tags:** `normalizar_tags()` se aplica al guardar y al actualizar fragmentos. La respuesta devuelve los tags normalizados.
- **`contenido`:** no vacío cuando se envía en un PATCH.
- **Body de PATCH:** al menos un campo editable; `{}` es `422`.
- **`tagueo`:** al menos un campo si se envía; `{}` es `422`; `origen` no vacío.
- **`metadata`:** reemplazo completo; `{}` es válido para limpiar.
- **`titulo` / `seccion`:** `""` es válido para limpiar.
- **`tags: []`:** válido para limpiar todos los tags.
- **Slug / id:** se buscan como strings; si no existen, `404`. No se valida el formato en la ruta para no filtrar información.
- **Serialización:** las respuestas de libro exponen `id`, no `_id`. `hash_texto` solo aparece en las respuestas administrativas.
- **Listados:** sin paginación ni filtros en esta parte.
- **Errores:** los mensajes no incluyen secretos ni valores de `MONGODB_URL`/`ADMIN_KEY`.

---

## Fuera de alcance

- Frontends React (App Usuario y Backoffice).
- Paginación, búsqueda textual o filtros por query params.
- Autenticación con roles o usuarios múltiples.
- Operaciones masivas (bulk) o restauración de libros eliminados.
- Historial de versiones de fragmentos o “deshacer”.
- Eliminación de sesiones de carga en tránsito al borrar un libro.
- Transacciones multi-colección o rollback distribuido.
- Servidor MCP multi-libro (`server.py`).
- Carga de imágenes o portadas.

---

## Decisiones propuestas a confirmar

| # | Decisión propuesta | Alternativa descartada |
|---|---|---|
| 1 | `PATCH /api/admin/fragmentos/{id}` plano | `PATCH /api/admin/libros/{slug}/fragmentos/{id}` anidado |
| 2 | `LibroAdminOut` con `hash_texto` | Reutilizar `LibroOut` sin hash para admin |
| 3 | Transiciones inválidas `409` sin incremento | `200` idempotente sin incremento |
| 4 | Publicar exige al menos un fragmento | Permitir publicar libros vacíos |
| 5 | DELETE de publicado incrementa versión | DELETE nunca incrementa versión |
| 6 | Listados ordenados por `creado` desc y `slug` asc | Orden por título o sin orden garantizado |
| 7 | PATCH con `metadata` que reemplaza | Merge profundo de metadata |
| 8 | `meta.version` +1 en PATCH real de publicado | Solo publicar/despublicar incrementan |
| 9 | `LibroOut` serializa `id` (no `_id`) con `serialization_alias` | Exponer `_id` de Mongo en la API |
| 10 | Normalizar `_id` ObjectId a `str` en lecturas Mongo | Delegar la conversión al driver o al serializador |
