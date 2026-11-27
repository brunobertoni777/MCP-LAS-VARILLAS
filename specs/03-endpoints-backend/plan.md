# plan.md — Parte 03: Endpoints restantes del Backend
# Taller MCP 3 · Las Varillas Digital

**Derivado de:** `specs/03-endpoints-backend/spec.md`  
**Estado:** BORRADOR — pendiente de aprobación  

---

## Enfoque de arquitectura

La Parte 03 completa la capa HTTP sin duplicar lógica de negocio. Los routers
orquestan casos de uso; el repositorio sigue siendo la única frontera de
persistencia. Las rutas administrativas y públicas comparten la misma
dependencia `get_repo`, de modo que el repositorio real se inyecta una sola vez
en `main.py` y los tests lo reemplazan por `FakeBookRepository`.

La regla central de versionado es: **`meta.version` cambia solo cuando cambia
lo que ve el catálogo público**. Publicar, despublicar, editar un fragmento de
un libro publicado y borrar un libro publicado incrementan la versión. Las
operaciones sobre borradores, los no-ops y los rechazos (`404`, `409`, `422`)
no la incrementan.

---

## Piezas y responsabilidades

| Pieza | Responsabilidad | Criterios |
|---|---|---|
| `models/libro.py` | `LibroOut` serializa `id` (no `_id`); nuevo `LibroAdminOut` con `hash_texto` | C1, C2, C9, C10 |
| `models/fragmento.py` | `TagueoPatch` para merge parcial; `FragmentoIn` con “al menos un campo” y `contenido` no vacío | C3, C4 |
| `models/respuestas.py` | `LibroDetalleOut`, `LibroDetalleAdminOut`, `FragmentoEditadoOut`, `TransicionLibroOut`, `EliminarLibroOut` | C2–C10 |
| `repositories/base.py` | Nuevos métodos `listar_libros(estado)` y `actualizar_fragmento(id, campos)` | C12 |
| `repositories/fake.py` | Implementación en memoria, orden determinístico y detección de no-op | C1, C5, C9, C12 |
| `repositories/mongo.py` | Implementación Mongo, normalización de `_id` y `modified_count` para no-op | C12, C15 |
| `routers/deps.py` | Dependencia compartida `get_repo` para admin y público | C11, C14 |
| `routers/presentadores.py` | Conversión `LibroDB → LibroOut/LibroAdminOut` y `FragmentoDB → FragmentoOut` | C1, C2, C9, C10 |
| `routers/admin.py` | Listado/detalle admin, PATCH, publicar/despublicar y DELETE | C1–C8 |
| `routers/publico.py` | Catálogo y detalle público sin autenticación | C9, C10, C11 |
| `main.py` | Monta el router público y comparte `get_repo` con el admin | C11, C14 |
| `tests/ayudas.py` | Fábricas de `LibroDB`/`FragmentoDB` y siembra del repo fake | C14 |
| `tests/test_mongo_repositorio.py` | Dobles de colección/cursor para probar Mongo sin red | C15 |

---

## Decisiones técnicas

1. **`listar_libros()` devuelve `LibroDB`, no `LibroOut`.**
   - El repositorio entrega el documento completo; los routers deciden qué
     exponer. El admin necesita `hash_texto`; el público no.
   - `listar_libros_publicados()` se conserva y delega en
     `listar_libros("publicado")` para no romper tests ni futuros consumidores.

2. **`actualizar_fragmento()` devuelve `True` solo si hubo cambio real.**
   - `FakeBookRepository` compara los valores actuales con los nuevos antes de
     escribir.
   - `MongoBookRepository` usa `matched_count > 0 and modified_count > 0`.
   - Los tags se normalizan dentro del repositorio, no en el router.
   - El repositorio no incrementa `meta.version`; esa decisión es del router,
     que conoce el estado del libro.

3. **El merge de `tagueo` se hace en el router.**
   - `TagueoPatch` distingue “campo omitido” de “campo enviado”.
   - El router lee el fragmento actual, mezcla solo los campos enviados y pasa
     el `tagueo` completo al repositorio. Así se conserva `origen` cuando solo
     se cambia `revisado`, y viceversa.
   - Si se envían `tags`, se fuerza `tagueo.origen = "manual"` después del
     merge, según C4.

4. **`LibroOut.id` usa `serialization_alias="id"`.**
   - El alias `_id` queda para validar documentos Mongo.
   - Las respuestas HTTP usan `id`, tal como exige el contrato.
   - `LibroAdminOut` hereda el comportamiento.

5. **Normalización de `_id` en Mongo.**
   - `obtener_libro()`, `listar_libros()` y `buscar_libro_por_hash()` convierten
     `_id` a `str` antes de `LibroDB.model_validate()`.
   - Sin esto, Pydantic intenta validar un `ObjectId` contra el campo `str` con
     alias `_id` y falla.

6. **Dependencia compartida sin romper imports existentes.**
   - `get_repo` se mueve a `routers/deps.py`.
   - `routers/admin.py` lo reexporta (`from routers.deps import get_repo`) para
     que `tests/test_main_admin.py` y `tests/test_admin_cargas.py` sigan
     funcionando sin cambios.
   - `main.py` importa `get_repo` desde `routers.deps` y lo usa en el
     `dependency_overrides` del lifespan; ambos routers comparten la misma
     función.

7. **Orden determinístico.**
   - Admin y público: `creado` descendente y `slug` ascendente.
   - Fake: ordenar primero por `slug` y luego, de forma estable, por `creado`
     descendente; normalizar `creado` naive a UTC para evitar comparaciones
     entre naive y aware.
   - Mongo: `.sort([("creado", DESCENDING), ("slug", ASCENDING)])`.

8. **Sin transacciones multi-colección.**
   - Primero se actualiza el libro/fragmento y luego se incrementa la versión.
   - Si el incremento falla, la excepción se propaga como `500`; no hay
     rollback distribuido en esta parte.
   - Se documenta como limitación conocida.

9. **Errores y mensajes.**
   - `404` para recurso inexistente.
   - `409` para transiciones inválidas o publicación sin fragmentos.
   - `422` para validación Pydantic.
   - `401` para admin sin clave o con clave inválida.
   - El detalle público de un borrador y de un slug inexistente es el mismo:
     `"Libro no encontrado."`.

10. **Tests sin red ni Mongo real.**
    - `FakeBookRepository` para la lógica funcional.
    - Dobles de colección/cursor para los métodos de `MongoBookRepository`.
    - `TestClient` sobre apps FastAPI mínimas y sobre `main.app`.
    - Sin `@pytest.mark.integration` obligatorio; la integración real queda
      fuera de la suite rápida.

---

## Contrato de repositorio

```python
# repositories/base.py
async def listar_libros(self, estado: str | None = None) -> list[LibroDB]:
    """Devuelve libros filtrados por estado, ordenados por creado desc y slug asc."""
    ...

async def actualizar_fragmento(self, id: str, campos: dict) -> bool:
    """Actualiza campos de un fragmento; normaliza tags; True solo si cambió."""
    ...
```

### `FakeBookRepository`

- `listar_libros(estado=None)`:
  - filtra por `estado` si no es `None`;
  - ordena por `slug` ascendente y luego por `creado` descendente;
  - devuelve los `LibroDB` completos.
- `listar_libros_publicados()`:
  - delega en `listar_libros("publicado")` y convierte a `LibroOut`.
- `actualizar_fragmento(id, campos)`:
  - devuelve `False` si el fragmento no existe;
  - normaliza `tags` con `normalizar_tags()` si vienen;
  - convierte `tagueo` a dict si llega como modelo Pydantic;
  - compara campo a campo contra el fragmento actual;
  - si no hay diferencias, devuelve `False` sin escribir;
  - si hay diferencias, valida y reemplaza el fragmento, y devuelve `True`.

### `MongoBookRepository`

- `listar_libros(estado=None)`:
  - query `{}` o `{"estado": estado}`;
  - `.sort([("creado", DESCENDING), ("slug", ASCENDING)])`;
  - normaliza `_id` a `str` con un helper `_documento_a_libro(doc)`.
- `obtener_libro()` y `buscar_libro_por_hash()` usan el mismo helper.
- `listar_libros_publicados()` delega en `listar_libros("publicado")`.
- `actualizar_fragmento(id, campos)`:
  - devuelve `False` si `campos` está vacío;
  - normaliza `tags` y `tagueo`;
  - ejecuta `update_one({"id": id}, {"$set": campos})`;
  - devuelve `matched_count > 0 and modified_count > 0`.

---

## Diseño de routers

### `routers/deps.py`

```python
def get_repo() -> BookRepository:
    return MongoBookRepository(get_db_async())
```

### `routers/presentadores.py`

```python
def libro_out(libro: LibroDB) -> LibroOut: ...
def libro_admin_out(libro: LibroDB) -> LibroAdminOut: ...
def fragmento_out(fragmento: FragmentoDB) -> FragmentoOut: ...
```

Se implementan con `model_validate(...)` sobre el dump del documento, sin
duplicar la lista de campos.

### `routers/admin.py` — rutas nuevas

| Método | Ruta | Respuesta | Lógica |
|---|---|---|---|
| `GET` | `/api/admin/libros` | `list[LibroAdminOut]` | `listar_libros()` + `libro_admin_out` |
| `GET` | `/api/admin/libros/{slug}` | `LibroDetalleAdminOut` | `obtener_libro` + `listar_fragmentos` |
| `PATCH` | `/api/admin/fragmentos/{fragmento_id}` | `FragmentoEditadoOut` | merge + `actualizar_fragmento` + versión |
| `POST` | `/api/admin/libros/{slug}/publicar` | `TransicionLibroOut` | validar estado/fragmentos + `actualizar_libro` + versión |
| `POST` | `/api/admin/libros/{slug}/despublicar` | `TransicionLibroOut` | validar estado + `actualizar_libro` + versión |
| `DELETE` | `/api/admin/libros/{slug}` | `EliminarLibroOut` | `eliminar_libro` + versión si estaba publicado |

Todas heredan la dependencia `validar_admin_key` del router. No se agrega
lógica de autenticación por endpoint.

#### Algoritmo de PATCH

```text
fragmento = obtener_fragmento(id)
si no existe: 404
libro = obtener_libro(fragmento.libro_slug)
si no existe: 404

campos = {}
para titulo, seccion, contenido, metadata:
    si el campo fue enviado y no es None: campos[campo] = valor

si tags fue enviado:
    campos["tags"] = tags

tagueo_actual = fragmento.tagueo.model_dump()
si tagueo fue enviado:
    parcial = tagueo.model_dump(exclude_unset=True)
    tagueo_actual.update(campos no nulos de parcial)

si tags fue enviado:
    tagueo_actual["origen"] = "manual"

si tags o tagueo fueron enviados:
    campos["tagueo"] = tagueo_actual

cambio = actualizar_fragmento(id, campos)
version = obtener_version()
si cambio y libro.estado == "publicado":
    version = incrementar_version()

return {fragmento: fragmento_out(obtener_fragmento(id)), version: version}
```

#### Algoritmo de publicar

```text
libro = obtener_libro(slug)
si no existe: 404
si estado == "publicado": 409
si listar_fragmentos(slug) está vacío: 409

actualizar_libro(slug, {"estado": "publicado"})
version = incrementar_version()
return {ok: true, slug, estado: "publicado", version}
```

#### Algoritmo de despublicar

```text
libro = obtener_libro(slug)
si no existe: 404
si estado == "borrador": 409

actualizar_libro(slug, {"estado": "borrador"})
version = incrementar_version()
return {ok: true, slug, estado: "borrador", version}
```

#### Algoritmo de DELETE

```text
libro = obtener_libro(slug)
si no existe: 404
estaba_publicado = libro.estado == "publicado"

eliminar_libro(slug)  # ya elimina fragmentos
version = incrementar_version() si estaba_publicado, si no obtener_version()
return {ok: true, slug, version}
```

### `routers/publico.py`

| Método | Ruta | Respuesta | Lógica |
|---|---|---|---|
| `GET` | `/api/libros` | `list[LibroOut]` | `listar_libros("publicado")` + `libro_out` |
| `GET` | `/api/libros/{slug}` | `LibroDetalleOut` | `obtener_libro` + estado publicado + `listar_fragmentos` |

Sin dependencia de autenticación. El detalle de un borrador responde `404` con
`"Libro no encontrado."`, igual que un slug inexistente.

---

## Impacto en `main.py`

1. Importar `publico_router` desde `routers.publico`.
2. Importar `get_repo` desde `routers.deps` (no desde `routers.admin`).
3. Agregar `app.include_router(publico_router)`.
4. Mantener el `dependency_overrides.setdefault(get_repo, lambda: repo)` del
   lifespan; al ser la misma función, cubre admin y público.
5. No tocar `/api/fundacion`, `/ws/chat`, CORS ni el montaje de assets.

`routers/admin.py` conserva la reexportación de `get_repo` para compatibilidad
con los tests existentes.

---

## Estrategia de tests

| Archivo | Tipo | Casos principales | Criterios |
|---|---|---|---|
| `tests/test_modelos_endpoints.py` | Unitario | `FragmentoIn` vacío/`contenido=""`/campos válidos; `TagueoPatch` vacío/origen vacío/parcial; `LibroAdminOut` con `hash_texto`; serialización `id`; modelos de respuesta | C1, C3, C4, C9 |
| `tests/test_repositorio_fake.py` (ampliar) | Unitario async | `listar_libros` con y sin filtro; orden; `listar_libros_publicados` delega; `actualizar_fragmento` cambia/no-op/no existe; tags normalizados; tagueo parcial | C1, C5, C9, C12 |
| `tests/test_mongo_repositorio.py` | Unitario con dobles | `_id` ObjectId → str; query y sort de `listar_libros`; `actualizar_fragmento` con `modified_count`; no-op; tags | C12, C15 |
| `tests/test_protocolo.py` (sin cambios) | Unitario | `isinstance` de ambos repos contra el protocolo ampliado | C12 |
| `tests/test_admin_libros.py` | Integración con `TestClient` | Listado admin con borradores y publicados; detalle con fragmentos ordenados; 404; publicar/despublicar; DELETE; versiones | C1, C2, C6, C7, C8, C13 |
| `tests/test_admin_fragmentos.py` | Integración con `TestClient` | PATCH contenido/tags/metadata/título/sección/tagueo; 422; 404; versión en publicado vs borrador; no-op | C3, C4, C5, C13 |
| `tests/test_publico.py` | Integración con `TestClient` | Catálogo solo publicados; orden; sin `hash_texto`; detalle publicado; borrador/inexistente 404 genérico; sin auth | C9, C10, C11 |
| `tests/test_autenticacion_endpoints.py` | Integración con `TestClient` | Matriz de todas las rutas admin sin clave/clave inválida → 401; rutas públicas sin clave → no 401 | C11 |
| `tests/test_main_admin.py` (ampliar) | Integración sobre `main.app` | Router público montado; admin y público comparten el repo inyectado | C11, C14 |

### Dobles de prueba

- `tests/ayudas.py`: fábricas `crear_libro_db(...)`, `crear_fragmento_db(...)`
  y `sembrar_libro(repo, libro, fragmentos)`.
- `tests/test_mongo_repositorio.py`: `CursorFalso` (registra `.sort()` y es
  async-iterable) y `ColeccionFalsa` (implementa `find`, `find_one` y
  `update_one` con `matched_count`/`modified_count`).
- No se usa `mongomock` ni se abre una conexión real.

---

## Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| El test de protocolo falla al agregar un método y todavía no está en ambos repos | Implementar el método en `base.py`, `fake.py` y `mongo.py` dentro de la misma tarea atómica |
| `LibroOut` sigue serializando `_id` | Test explícito de JSON con `id` y ausencia de `_id` |
| `get_repo` deja de ser importable desde `routers.admin` | Reexportación explícita y regresión de `tests/test_main_admin.py` |
| No-op detectado de forma distinta en Fake y Mongo | Fake compara valores; Mongo usa `modified_count`; tests paralelos por implementación |
| `TagueoInfo` pierde `origen` al parsear un PATCH parcial | `TagueoPatch` con campos opcionales y merge en el router |
| Fechas naive y aware rompen el orden | Helper que asume UTC para naive; tests con fechas aware |
| Doble incremento de versión | Un único punto de incremento por endpoint; tests de versión exacta |
| Borradores filtrados en el catálogo público | `listar_libros("publicado")` y `404` genérico en detalle |
| `401` vs `422` por orden de dependencias | La dependencia de auth está a nivel de router; tests usan bodies válidos |
| Mongo real no probado en la suite | Dobles de colección/cursor; integración real fuera de alcance |
| Condiciones de carrera entre lectura y escritura | Documentadas como fuera de alcance; no hay transacciones multi-colección |

---

## Verificación

```bash
# Suite completa
python -m pytest -q

# Suites nuevas
python -m pytest tests/test_modelos_endpoints.py -q
python -m pytest tests/test_repositorio_fake.py -q
python -m pytest tests/test_mongo_repositorio.py -q
python -m pytest tests/test_admin_libros.py -q
python -m pytest tests/test_admin_fragmentos.py -q
python -m pytest tests/test_publico.py -q
python -m pytest tests/test_autenticacion_endpoints.py -q

# No regresión de frontend (no se toca en esta parte)
npm --prefix frontend test
```

**Criterio de cierre:**

- [ ] Los 136 tests existentes siguen verdes.
- [ ] Todos los tests nuevos pasan.
- [ ] La suite completa tarda menos de 5 segundos.
- [ ] Ningún test individual supera los 2 segundos.
- [ ] `specs/03-endpoints-backend/tasks.md` queda con todas las tareas `[x]`.
- [ ] `specs/03-endpoints-backend/verificacion.md` documenta C1–C15 con evidencia.
- [ ] `docs/prompts.md` registra la sesión de especificación y, al cerrar, los resultados.
