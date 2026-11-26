# spec.md — Parte 01: Base de Datos MongoDB
# Taller MCP 3 · Las Varillas Digital

**Estado:** BORRADOR — pendiente de aprobación  
**Criterios cubiertos:** A1 · A2 · A3 · A4 · A5 · A6  
**Precondición:** `CLAUDE.md` aprobado.  
**Postcondición:** `plan.md` y `tasks.md` derivables de este documento.

---

## Contexto

El Taller 2.2 usa `fundacion.json` (5 documentos planos) como única fuente de
datos, leída con `lru_cache` una vez por proceso. El Taller 3 reemplaza ese
mecanismo por MongoDB con tres colecciones (`libros`, `fragmentos`, `meta`) y
un patrón de repositorio que permita tests unitarios sin red.

---

## A1 — Protocolo `BookRepository`

### Propósito

Clase base abstracta (usando `typing.Protocol`) que define el contrato que
deben cumplir tanto `FakeBookRepository` como `MongoBookRepository`.
Toda la lógica de negocio (servicios, routers, agente) recibe una instancia
que satisface este protocolo — nunca una clase concreta.

### Métodos requeridos

```
# --- Libros ---
listar_libros_publicados() -> list[LibroOut]
    Devuelve todos los libros con estado "publicado".

obtener_libro(slug: str) -> LibroDB | None
    Devuelve el documento completo del libro o None si no existe.

crear_libro(libro: LibroIn) -> str
    Inserta un nuevo libro con estado "borrador". Devuelve el _id como str.

actualizar_libro(slug: str, campos: dict) -> bool
    Actualiza campos arbitrarios del libro. Devuelve True si se modificó.

eliminar_libro(slug: str) -> bool
    Elimina el libro y todos sus fragmentos. Devuelve True si existía.

# --- Fragmentos ---
listar_fragmentos(libro_slug: str) -> list[FragmentoOut]
    Devuelve todos los fragmentos de un libro, ordenados por `orden`.

obtener_fragmento(id: str) -> FragmentoDB | None
    Busca por el campo `id` (ej: "fundacion_01"). No por `_id`.

guardar_fragmentos(fragmentos: list[FragmentoDB]) -> None
    Inserta o reemplaza (upsert por campo `id`) todos los fragmentos de
    un libro. Aplica normalización de tags antes de persistir.

eliminar_fragmentos(libro_slug: str) -> int
    Elimina todos los fragmentos de un libro. Devuelve cantidad eliminada.

buscar_por_tags(tags: list[str], libro_slug: str | None) -> list[FragmentoOut]
    Busca fragmentos que tengan AL MENOS uno de los tags dados.
    Si `libro_slug` no es None, filtra solo ese libro.

# --- Meta ---
obtener_version() -> int
    Lee `meta.version` del documento `{"_id": "corpus"}`. Si no existe,
    devuelve 0.

incrementar_version() -> int
    Incrementa `meta.version` con `$inc: 1` atómicamente. Devuelve el
    nuevo valor.
```

### Notas de diseño

- Todos los métodos son **async** en `MongoBookRepository` (usa `AsyncMongoClient`).
- En `FakeBookRepository` pueden ser async o sync (con `async def` que no hace
  await), lo que importa es que la firma sea compatible con `await repo.método()`.
- El protocolo vive en `repositories/base.py`. No importa directamente
  `pymongo` ni ningún driver.

---

## A2 — `FakeBookRepository`

### Propósito

Implementación en memoria del protocolo `BookRepository`, usada
exclusivamente en tests. No abre ninguna conexión de red.

### Comportamiento

- Almacena libros en `dict[str, LibroDB]` (clave: `slug`).
- Almacena fragmentos en `dict[str, FragmentoDB]` (clave: campo `id`).
- Almacena versión en `int` (empieza en `0`).
- El método `guardar_fragmentos` aplica la misma función `normalizar_tags`
  que usa `MongoBookRepository` (importada de `services/tagger.py`).
- El constructor acepta datos iniciales opcionales para pre-poblar el estado.
- Cada test debe crear su propia instancia (sin estado compartido entre tests).

### Archivo

`repositories/fake.py`

---

## A3 — `MongoBookRepository`

### Propósito

Implementación real del protocolo `BookRepository` usando
`pymongo.AsyncMongoClient` para ser compatible con FastAPI (async).

### Conexión

- El cliente se crea una sola vez en `db.py` (singleton por proceso).
- `get_db_async()` devuelve la instancia de `AsyncDatabase` usando
  `MONGODB_URL` y `MONGODB_DB` del entorno.
- `get_db_sync()` devuelve `pymongo.MongoClient(...)[MONGODB_DB]`
  para uso en `server.py` (proceso MCP síncrono).

### Validación al arrancar

Al inicializar la aplicación (`lifespan` de FastAPI), se ejecuta:

```python
await db.command("ping")
logger.info("✓ MongoDB conectado")
```

Si falla, se lanza una excepción que detiene el arranque. El mensaje de
error **nunca** incluye la URI ni credenciales.

### Índices requeridos (se crean con `create_index` si no existen)

| Colección | Campo(s) | Tipo | Único |
|---|---|---|---|
| `libros` | `slug` | Ascendente | Sí |
| `libros` | `estado` | Ascendente | No |
| `fragmentos` | `id` | Ascendente | Sí |
| `fragmentos` | `libro_slug` | Ascendente | No |
| `fragmentos` | `tags` | Ascendente | No |
| `fragmentos` | `(libro_slug, orden)` | Compuesto ascendente | No |

La creación de índices ocurre en el `lifespan` de FastAPI, después del
`ping`. Si el índice ya existe, `create_index` lo ignora (idempotente).

### Archivo

`repositories/mongo.py`

---

## A4 — Colección `libros`

### Esquema de documento

| Campo | Tipo Python | Tipo BSON | Restricciones |
|---|---|---|---|
| `_id` | `ObjectId` | ObjectId | Auto-generado por Mongo |
| `slug` | `str` | String | Único, solo `[a-z0-9-]`, requerido |
| `titulo` | `str` | String | Requerido, no vacío |
| `autor` | `str` | String | Requerido, no vacío |
| `anio` | `int` | Int32 | Requerido, entre 1800 y 2100 |
| `fuente_tipo` | `Literal["primaria", "secundaria"]` | String | Requerido |
| `estado` | `Literal["borrador", "publicado"]` | String | Default: `"borrador"` |
| `resumen` | `str` | String | Puede estar vacío, default `""` |
| `temas` | `list[str]` | Array | Tags del libro (normalizados), default `[]` |
| `hash_texto` | `str \| None` | String \| Null | SHA-256 hex del texto ensamblado; None hasta finalizar |
| `creado` | `datetime` | Date | UTC, auto-generado al insertar |

### Modelos Pydantic

```
LibroIn         ← lo que recibe POST /api/admin/libros (sin _id, sin estado, sin hash, sin creado)
LibroOut        ← lo que devuelve GET /api/libros (solo publicados, sin hash_texto)
LibroDB         ← representación interna completa (todos los campos)
```

**Regla de slug:** El `slug` se acepta del cliente o, si no se provee,
se genera automáticamente desde `titulo` (minúsculas, sin tildes, espacios → `-`,
solo caracteres `[a-z0-9-]`). La unicidad la garantiza el índice de Mongo.

---

## A5 — Colección `fragmentos`

### Esquema de documento

| Campo | Tipo Python | Tipo BSON | Restricciones |
|---|---|---|---|
| `_id` | `ObjectId` | ObjectId | Auto-generado |
| `id` | `str` | String | Único, formato `{slug}_{orden:02d}` (ej: `fundacion_01`) |
| `libro_id` | `str` | String | `_id` del libro padre (como str) |
| `libro_slug` | `str` | String | Slug del libro padre (desnormalizado para queries rápidas) |
| `orden` | `int` | Int32 | Entero ≥ 1, correlativo dentro del libro |
| `seccion` | `str` | String | Nombre de la sección (del último `#` antes del fragmento), puede ser `""` |
| `titulo` | `str` | String | Título del fragmento (puede coincidir con `seccion`), puede ser `""` |
| `contenido` | `str` | String | Texto del fragmento, entre 800 y 1500 chars |
| `tags` | `list[str]` | Array | Normalizados (minúsculas, sin tildes, sin duplicados, ordenados) |
| `metadata` | `dict` | Object | Objeto libre, default `{}` |
| `tagueo` | `TagueoInfo` | Object | Ver abajo |

#### Sub-documento `tagueo`

| Campo | Tipo | Descripción |
|---|---|---|
| `origen` | `Literal["automatico", "manual"]` | `"automatico"` si lo sugirió el Tagger; `"manual"` si lo editó un admin |
| `revisado` | `bool` | `False` hasta que un admin apruebe los tags en el Backoffice |

### Normalización de tags (obligatoria al guardar)

La función `normalizar_tags(tags: list[str]) -> list[str]` en
`services/tagger.py` aplica, en este orden:

1. `.strip()` a cada tag.
2. Minúsculas (`.lower()`).
3. Quitar diacríticos: `unicodedata.normalize("NFD", s)` → filtrar categoría `"Mn"`.
4. Eliminar duplicados (conservar orden de primera aparición antes de ordenar).
5. Ordenar alfabéticamente.
6. Descartar strings vacíos resultantes.

**Esta función se usa tanto en `FakeBookRepository` como en `MongoBookRepository`.**

### Modelos Pydantic

```
FragmentoIn     ← entrada para PATCH (campos opcionales)
FragmentoOut    ← salida pública (sin _id, sin libro_id)
FragmentoDB     ← representación interna completa
TagueoInfo      ← sub-modelo para el campo tagueo
```

---

## A6 — Colección `meta`

### Propósito

Permite que el subproceso MCP (`server.py`) detecte cuándo se publicó un
nuevo libro sin necesidad de reiniciar. El proceso MCP guarda la última
versión que conoce y, antes de responder a cada herramienta, consulta si
`meta.version` cambió.

### Esquema de documento

```json
{
  "_id": "corpus",
  "version": 0
}
```

- Siempre hay exactamente **un** documento en esta colección.
- `version` empieza en `0` y solo sube (nunca baja).
- Se incrementa con `$inc: {"version": 1}` atómicamente en
  `POST /api/admin/libros/{slug}/publicar` y `POST .../despublicar`.

### Inicialización

El script `seed_from_json.py` y el `lifespan` de FastAPI deben asegurar
que el documento exista con `update_one({"_id": "corpus"}, {"$setOnInsert": {"version": 0}}, upsert=True)`.

---

## A-seed — Script `seed_from_json.py`

### Propósito

Migrar los 5 documentos de `fundacion.json` a MongoDB como el primer libro
de la biblioteca ("Fundación de Las Varillas"). Es el punto de entrada para
el entorno de desarrollo y debe poder ejecutarse múltiples veces sin
duplicar datos (**idempotente**).

### Comportamiento esperado

1. Conecta a MongoDB usando `MONGODB_URL` y `MONGODB_DB` (lee `.env`).
2. Inicializa `meta` con `upsert` si no existe.
3. Para el libro con `slug: "fundacion-las-varillas"`:
   - Si ya existe (por slug), **no lo sobreescribe** — imprime "ya existe, omitiendo".
   - Si no existe, lo inserta con:
     - `titulo: "Fundación de Las Varillas"`
     - `autor: "Varios autores"`
     - `anio: 2024` (año de digitalización)
     - `fuente_tipo: "primaria"`
     - `estado: "borrador"`
4. Para cada fragmento derivado de los 5 documentos:
   - El `contenido` de cada documento JSON se convierte directamente en un
     fragmento (no se fragmenta por tamaño ya que son textos cortos).
   - Los tags se normalizan con `normalizar_tags()`.
   - Upsert por campo `id` → si ya existe, no duplica.
5. Imprime un resumen: `"Libros insertados: N, fragmentos insertados: M"`.

### Campos del libro raíz

| Campo | Valor fijo para el seed |
|---|---|
| `slug` | `"fundacion-las-varillas"` |
| `titulo` | `"Fundación de Las Varillas"` |
| `autor` | `"Varios autores"` |
| `anio` | `2024` |
| `fuente_tipo` | `"primaria"` |
| `estado` | `"borrador"` |
| `resumen` | `"Recopilación de teorías sobre el origen histórico de la ciudad."` |
| `temas` | `["fundacion", "historia", "las varillas"]` (normalizados) |

---

## Criterios de aceptación de la spec completa

Antes de cerrar esta spec como APROBADA, se debe poder afirmar:

- [ ] `FakeBookRepository` pasa todos los tests de `tests/test_repositorio_fake.py`.
- [ ] `normalizar_tags` pasa todos los tests de `tests/test_modelos.py` (casos: tildes, mayúsculas, duplicados, vacíos).
- [ ] `MongoBookRepository` crea los índices sin error en un Mongo limpio.
- [ ] `seed_from_json.py` ejecutado dos veces produce el mismo estado en la DB.
- [ ] El `lifespan` de FastAPI loguea `✓ MongoDB conectado` sin exponer credenciales.
- [ ] Si `MONGODB_URL` apunta a un servidor inexistente, el arranque falla con mensaje claro.

---

## Fuera de alcance de esta spec

- Endpoints HTTP (cubiertos en `specs/02-endpoints/`).
- Lógica de fragmentación del texto en bloques 800-1500 (cubierta en `specs/03-fragmentador/`).
- Protocolo Tagger (cubierto en `specs/04-tagger/`).
- Frontend y Backoffice (cubiertos en `specs/05-frontend/`).
- Servidor MCP multi-libro (cubierto en `specs/06-mcp/`).
