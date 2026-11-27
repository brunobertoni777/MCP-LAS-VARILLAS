# tasks.md — Parte 03: Endpoints restantes del Backend
# Taller MCP 3 · Las Varillas Digital

**Derivado de:** `specs/03-endpoints-backend/plan.md`  
**Estado:** EN CURSO — T1–T4 completadas; T5–T10 pendientes

> Convención de estado: `[ ]` pendiente · `[~]` en curso · `[x]` hecho · `[!]` bloqueado

> Ciclo obligatorio por tarea: **Rojo** (test que falla) → **Verde** (implementación mínima) → **Refactor** (sin cambiar comportamiento).  
> Cada tarea termina con su suite específica en verde antes de pasar a la siguiente.

---

## T1 — Contratos Pydantic y serialización

**Estado:** `[x]`  
**Cubre:** C1, C2, C3, C4, C9, C10  
**Archivos:** `models/libro.py`, `models/fragmento.py`, `models/respuestas.py`, `tests/ayudas.py`, `tests/test_modelos_endpoints.py`

### Rojo

- [x] Crear `tests/ayudas.py` con fábricas reutilizables:
  - `crear_libro_db(slug, estado="borrador", creado=None, hash_texto=None, ...)`
  - `crear_fragmento_db(id, libro_slug, orden=1, contenido="Texto", ...)`
  - `sembrar_libro(repo, libro, fragmentos=())`
- [x] Crear `tests/test_modelos_endpoints.py` con:
  - `FragmentoIn()` → `ValidationError` (sin campos).
  - `FragmentoIn(contenido="")` → `ValidationError`.
  - `FragmentoIn(titulo="")`, `FragmentoIn(tags=[])`, `FragmentoIn(metadata={})` → válidos.
  - `FragmentoIn(tagueo={"revisado": True})` → válido y `tagueo.origen is None`.
  - `FragmentoIn(tagueo={})` → `ValidationError`.
  - `TagueoPatch(origen="")` → `ValidationError`.
  - `LibroAdminOut` incluye `hash_texto`.
  - `LibroOut(...).model_dump(by_alias=True)` devuelve `id` y no `_id`.
  - Los modelos de `models/respuestas.py` se instancian y anidan correctamente.
- [x] Ejecutar `python -m pytest tests/test_modelos_endpoints.py -q` y confirmar el rojo (`ImportError` o `ValidationError` inesperado).

**Resultado del rojo:** 26 tests fallaron y 10 pasaron; los fallos corresponden a `ImportError` de `TagueoPatch`, `LibroAdminOut` y `models/respuestas.py`, más los casos de `FragmentoIn` vacío y serialización `_id`.

### Verde

- [x] En `models/libro.py`:
  - cambiar `LibroOut.id` a `Field(alias="_id", serialization_alias="id")`;
  - agregar `LibroAdminOut(LibroOut)` con `hash_texto: str | None = None`.
- [x] En `models/fragmento.py`:
  - agregar `TagueoPatch` con `origen: str | None` (`min_length=1`), `revisado: bool | None` y validador de “al menos uno”;
  - cambiar `FragmentoIn.tagueo` a `TagueoPatch | None`;
  - `FragmentoIn.contenido: str | None = Field(default=None, min_length=1)`;
  - validador `FragmentoIn` de “al menos un campo editable”.
- [x] Crear `models/respuestas.py` con:
  - `LibroDetalleOut`, `LibroDetalleAdminOut`;
  - `FragmentoEditadoOut`;
  - `TransicionLibroOut`;
  - `EliminarLibroOut`.

**Resultado del verde:** 36 tests de T1 en verde.

### Refactor

- [x] Revisar docstrings y nombres en español.
- [x] Confirmar que `LibroDB` conserva el alias `_id` sin `serialization_alias`.
- [x] Ejecutar `python -m pytest tests/test_modelos.py tests/test_modelos_endpoints.py -q`.

**Resultado del refactor:** sin cambios adicionales; modelos y docstrings consistentes con el estilo del proyecto.

### Criterio de aceptación

- [x] Los modelos nuevos validan y serializan según el contrato.
- [x] `LibroOut` y `LibroAdminOut` exponen `id`, nunca `_id`.
- [x] Los 136 tests existentes siguen verdes.

**Suite completa:** 172 tests en verde (136 previos + 36 nuevos), 1.75 s.

---

## T2 — `listar_libros()` en protocolo, Fake y Mongo

**Estado:** `[x]`  
**Cubre:** C1, C9, C12, C15  
**Archivos:** `repositories/base.py`, `repositories/fake.py`, `repositories/mongo.py`, `tests/test_repositorio_fake.py`, `tests/test_mongo_repositorio.py`

### Rojo

- [x] Agregar a `BookRepository`:
  ```python
  async def listar_libros(self, estado: str | None = None) -> list[LibroDB]: ...
  ```
- [x] Ampliar `tests/test_repositorio_fake.py`:
  - `listar_libros()` devuelve todos los libros.
  - `listar_libros("publicado")` y `listar_libros("borrador")` filtran.
  - `listar_libros("inexistente")` devuelve `[]`.
  - Orden: `creado` descendente y `slug` ascendente; empate de `creado` por `slug`.
  - `listar_libros_publicados()` devuelve `LibroOut` con `id` y delega en el método nuevo.
- [x] Crear `tests/test_mongo_repositorio.py` con `CursorFalso` y `ColeccionFalsa`:
  - `listar_libros()` convierte `_id` `ObjectId` a `str` y valida `LibroDB`.
  - `listar_libros("publicado")` pasa `{"estado": "publicado"}` a `find`.
  - El cursor recibe `.sort([("creado", DESCENDING), ("slug", ASCENDING)])`.
  - `obtener_libro()` y `buscar_libro_por_hash()` normalizan `_id`.
  - `listar_libros_publicados()` delega en `listar_libros("publicado")`.
- [x] Ejecutar `python -m pytest tests/test_repositorio_fake.py tests/test_mongo_repositorio.py tests/test_protocolo.py -q` y confirmar el rojo.

**Resultado del rojo:** 13 tests fallaron y 14 pasaron. Los fallos fueron `AttributeError` por `listar_libros` inexistente y `ValidationError` al validar `_id` como `ObjectId`.

### Verde

- [x] Implementar `listar_libros()` en `FakeBookRepository`:
  - filtrar por estado;
  - ordenar por `creado` descendente y `slug` ascendente;
  - normalizar `creado` naive a UTC.
- [x] Implementar `listar_libros_publicados()` como delegación en ambos repos.
- [x] Implementar `listar_libros()` en `MongoBookRepository`:
  - query `{}` o `{"estado": estado}`;
  - `.sort([("creado", DESCENDING), ("slug", ASCENDING)])`;
  - helper `_documento_a_libro(doc)` que convierte `_id` a `str`.
- [x] Usar `_documento_a_libro` también en `obtener_libro()` y `buscar_libro_por_hash()`.

**Resultado del verde:** 27 tests en verde en la suite específica.

### Refactor

- [x] Extraer helpers privados de orden y conversión (`_creado_utc`, `_clave_orden_libro`, `_a_libro_out`, `_documento_a_libro`).
- [x] Evitar duplicar la construcción de `LibroOut` en `listar_libros_publicados`.
- [x] Ejecutar `python -m pytest tests/test_repositorio_fake.py tests/test_mongo_repositorio.py tests/test_protocolo.py -q`.

**Resultado del refactor:** sin cambios funcionales adicionales; helpers documentados y reutilizados.

### Criterio de aceptación

- [x] `FakeBookRepository` y `MongoBookRepository` cumplen el protocolo ampliado.
- [x] El orden es determinístico en ambas implementaciones.
- [x] Las lecturas Mongo aceptan `_id` tipo `ObjectId` sin fallar.
- [x] Los tests existentes de `FakeBookRepository` siguen verdes.

**Suite completa:** 186 tests en verde (172 previos + 14 nuevos), 1.82 s.

---

## T3 — `actualizar_fragmento()` en protocolo, Fake y Mongo

**Estado:** `[x]`  
**Cubre:** C3, C4, C5, C12, C15  
**Archivos:** `repositories/base.py`, `repositories/comun.py`, `repositories/fake.py`, `repositories/mongo.py`, `tests/test_repositorio_fake.py`, `tests/test_mongo_repositorio.py`

### Rojo

- [x] Agregar a `BookRepository`:
  ```python
  async def actualizar_fragmento(self, id: str, campos: dict) -> bool: ...
  ```
- [x] Ampliar `tests/test_repositorio_fake.py`:
  - fragmento inexistente → `False`;
  - cambio de `contenido` → `True` y persistido;
  - cambio de `tags` → normalizados (`["Ferrocarril", "estación"]` → `["ferrocarril", "estacion"]`);
  - cambio de `tagueo` completo (dict) → persistido; el merge parcial se prueba en T5;
  - mismo valor → `False` y sin cambios;
  - mismos tags después de normalizar → `False`;
  - `metadata={}` limpia → `True`;
  - `titulo=""` limpia → `True`.
- [x] Ampliar `tests/test_mongo_repositorio.py`:
  - inexistente (`matched_count=0`) → `False`;
  - cambio real (`matched_count=1`, `modified_count=1`) → `True`;
  - no-op (`matched_count=1`, `modified_count=0`) → `False`;
  - `campos={}` → `False` sin llamar a `update_one`;
  - tags normalizados antes del `$set`.
- [x] Ejecutar `python -m pytest tests/test_repositorio_fake.py tests/test_mongo_repositorio.py tests/test_protocolo.py -q` y confirmar el rojo.

**Resultado del rojo:** 14 tests fallaron y 27 pasaron, todos por `AttributeError: actualizar_fragmento` inexistente.

> **Nota de contrato:** `normalizar_tags()` conserva el orden de primera aparición, no ordena alfabéticamente. El ejemplo del contrato vigente es `["Ferrocarril", "estación"]` → `["ferrocarril", "estacion"]`. La discrepancia con la regla 4 de `CLAUDE.md` (orden alfabético) queda pendiente de decisión; no se modificó en T3.

### Verde

- [x] Implementar `actualizar_fragmento()` en `FakeBookRepository`:
  - devolver `False` si no existe;
  - normalizar tags y convertir `tagueo` a dict;
  - comparar campo a campo;
  - devolver `False` si no hay diferencias;
  - validar y reemplazar el fragmento si hay cambios.
- [x] Implementar `actualizar_fragmento()` en `MongoBookRepository`:
  - devolver `False` si `campos` está vacío;
  - normalizar tags y `tagueo`;
  - `update_one({"id": id}, {"$set": campos})`;
  - devolver `matched_count > 0 and modified_count > 0`.

**Resultado del verde:** 41 tests en verde en la suite específica.

### Refactor

- [x] Extraer un helper de normalización de campos si reduce duplicación (`repositories/comun.py` → `normalizar_cambios_fragmento`).
- [x] Revisar que el repositorio no incremente `meta.version`.
- [x] Ejecutar la suite de repositorios y protocolo.

**Resultado del refactor:** helper compartido por Fake y Mongo; `actualizar_fragmento` no llama a `incrementar_version`.

### Criterio de aceptación

- [x] `actualizar_fragmento()` devuelve `True` solo con cambios reales.
- [x] Los tags se normalizan en el repositorio.
- [x] Ambas implementaciones respetan el mismo contrato.

**Suite completa:** 200 tests en verde (186 previos + 14 nuevos), 2.29 s.

---

## T4 — Dependencia compartida y lectura administrativa

**Estado:** `[x]`  
**Cubre:** C1, C2, C11  
**Archivos:** `routers/deps.py`, `routers/presentadores.py`, `routers/admin.py`, `main.py`, `tests/test_admin_libros.py`

### Rojo

- [x] Crear `tests/test_admin_libros.py` con un `TestClient` sobre una app mínima que incluya `admin_router` y sobreescriba `get_repo`.
- [x] Casos:
  - `GET /api/admin/libros` devuelve borradores y publicados, con `id`, `hash_texto`, `estado`, `creado`, y sin `_id`.
  - Orden `creado` descendente y `slug` ascendente.
  - Lista vacía → `[]`.
  - `GET /api/admin/libros/{slug}` devuelve `{libro, fragmentos}` con fragmentos por `orden` y sin `_id` en `libro`.
  - Un borrador es visible para el admin.
  - Slug inexistente → `404`.
- [x] Ejecutar `python -m pytest tests/test_admin_libros.py -q` y confirmar el rojo (`404` por rutas inexistentes).

**Resultado del rojo:** 6 tests fallaron: `405 Method Not Allowed` en el listado y `404` en el detalle con detalle `"Not Found"`.

### Verde

- [x] Crear `routers/deps.py` con `get_repo()`.
- [x] En `routers/admin.py`, reexportar `get_repo` y eliminar la definición local.
- [x] Crear `routers/presentadores.py` con `libro_out`, `libro_admin_out`, `fragmento_out`.
- [x] Agregar `GET /api/admin/libros` y `GET /api/admin/libros/{slug}`.
- [x] En `main.py`, importar `get_repo` desde `routers.deps`.

**Resultado del verde:** 6 tests de T4 en verde.

### Refactor

- [x] Revisar que `routers/admin.py` no tenga imports sin usar (`get_db_async`, `MongoBookRepository`).
- [x] Confirmar que `tests/test_admin_cargas.py` y `tests/test_main_admin.py` siguen importando `get_repo` desde `routers.admin`.
- [x] Ejecutar `python -m pytest tests/test_admin_libros.py tests/test_admin_cargas.py tests/test_main_admin.py -q`.

**Resultado del refactor:** 25 tests en verde en la suite de admin; imports limpiados y `get_repo` compartido desde `routers/deps.py`.

### Criterio de aceptación

- [x] El listado y el detalle admin funcionan con `FakeBookRepository`.
- [x] Los tests existentes de admin y `main.py` siguen verdes.
- [x] `get_repo` es compartido por ambos routers.

**Suite completa:** 206 tests en verde (200 previos + 6 nuevos), 1.94 s.

---

## T5 — PATCH de fragmentos y versionado

**Estado:** `[ ]`  
**Cubre:** C3, C4, C5, C11, C13  
**Archivos:** `routers/admin.py`, `tests/test_admin_fragmentos.py`

### Rojo

- [ ] Crear `tests/test_admin_fragmentos.py` con `TestClient` y `FakeBookRepository`.
- [ ] Casos de contenido y campos:
  - PATCH `contenido` → `200`, contenido actualizado, `version` actual en borrador.
  - PATCH `tags` → normalizados y `tagueo.origen == "manual"`; `tags: []` limpia.
  - PATCH `metadata` → reemplaza; `{}` limpia.
  - PATCH `titulo` y `seccion` con valor → reemplazan; `""` limpia.
  - PATCH `tagueo={"revisado": true}` → conserva `origen`.
  - PATCH `tagueo={"origen": "manual"}` → conserva `revisado`.
  - PATCH `tags` + `tagueo.origen` → gana `"manual"`.
- [ ] Casos de versión:
  - borrador con cambio real → `meta.version` no cambia.
  - publicado con cambio real → `meta.version` +1 exacto.
  - publicado sin cambios reales → `meta.version` no cambia.
- [ ] Casos de error:
  - fragmento inexistente → `404`.
  - body `{}` → `422`.
  - `contenido=""` → `422`.
  - `tagueo={}` → `422`.
  - tipo inválido (por ejemplo `{"contenido": 123}` o `{"tags": "no-lista"}`) → `422`.
- [ ] Ejecutar `python -m pytest tests/test_admin_fragmentos.py -q` y confirmar el rojo.

### Verde

- [ ] Agregar `PATCH /api/admin/fragmentos/{fragmento_id}`.
- [ ] Implementar el merge de `TagueoPatch` con `exclude_unset=True`.
- [ ] Forzar `tagueo.origen = "manual"` cuando se envían `tags`.
- [ ] Llamar a `actualizar_fragmento()` y decidir la versión:
  - `True` + libro publicado → `incrementar_version()`;
  - resto → `obtener_version()`.
- [ ] Devolver `FragmentoEditadoOut` con el fragmento relectado.

### Refactor

- [ ] Extraer `_construir_campos_patch(fragmento, cambios)` si el endpoint supera ~40 líneas.
- [ ] Revisar que no se modifiquen campos ausentes.
- [ ] Ejecutar `python -m pytest tests/test_admin_fragmentos.py tests/test_repositorio_fake.py -q`.

### Criterio de aceptación

- [ ] Todos los campos editables se comportan según la spec.
- [ ] La versión se incrementa exactamente una vez y solo cuando corresponde.
- [ ] Los errores de validación son `422` y el recurso ausente es `404`.

---

## T6 — Publicar y despublicar

**Estado:** `[ ]`  
**Cubre:** C6, C7, C11, C13  
**Archivos:** `routers/admin.py`, `tests/test_admin_libros.py`

### Rojo

- [ ] Ampliar `tests/test_admin_libros.py`:
  - publicar borrador con fragmentos → `200`, `estado="publicado"`, versión +1;
  - publicar ya publicado → `409`, versión sin cambios;
  - publicar sin fragmentos → `409`, estado sigue `borrador`, versión sin cambios;
  - publicar inexistente → `404`;
  - despublicar publicado → `200`, `estado="borrador"`, versión +1;
  - despublicar borrador → `409`, versión sin cambios;
  - despublicar inexistente → `404`.
- [ ] Ejecutar `python -m pytest tests/test_admin_libros.py -q` y confirmar el rojo.

**Nota:** la comprobación de que el libro aparece en `GET /api/libros` tras publicar y desaparece tras despublicar se completa en T8, cuando el router público ya existe.

### Verde

- [ ] Agregar `POST /api/admin/libros/{slug}/publicar`.
- [ ] Agregar `POST /api/admin/libros/{slug}/despublicar`.
- [ ] Validar estado y fragmentos antes de actualizar.
- [ ] Incrementar `meta.version` solo en la transición exitosa.

### Refactor

- [ ] Extraer `_obtener_libro_o_404(slug, repo)` y, si aplica, `_transicionar_libro`.
- [ ] Revisar mensajes de error en español.
- [ ] Ejecutar `python -m pytest tests/test_admin_libros.py -q`.

### Criterio de aceptación

- [ ] Las transiciones válidas cambian el estado y la versión exactamente una vez.
- [ ] Las transiciones inválidas responden `409` sin efectos.
- [ ] Un libro sin fragmentos no se puede publicar.

---

## T7 — DELETE de libro

**Estado:** `[ ]`  
**Cubre:** C8, C11, C13  
**Archivos:** `routers/admin.py`, `tests/test_admin_libros.py`

### Rojo

- [ ] Ampliar `tests/test_admin_libros.py`:
  - DELETE de publicado → `200`, libro y fragmentos eliminados, versión +1, detalle admin posterior `404`;
  - DELETE de borrador → `200`, versión sin cambios;
  - DELETE inexistente → `404`;
  - segundo DELETE del mismo slug → `404`.
- [ ] Ejecutar `python -m pytest tests/test_admin_libros.py -q` y confirmar el rojo.

### Verde

- [ ] Agregar `DELETE /api/admin/libros/{slug}`.
- [ ] Leer el libro antes de borrar para saber si estaba publicado.
- [ ] Usar `eliminar_libro()` (ya elimina fragmentos).
- [ ] Incrementar la versión solo si estaba publicado.

### Refactor

- [ ] Revisar que no queden fragmentos huérfanos.
- [ ] Ejecutar `python -m pytest tests/test_admin_libros.py tests/test_repositorio_fake.py -q`.

### Criterio de aceptación

- [ ] El borrado elimina libro y fragmentos.
- [ ] La versión cambia solo si el libro borrado era público.
- [ ] El recurso ausente responde `404`.

---

## T8 — Router público y montaje en `main.py`

**Estado:** `[ ]`  
**Cubre:** C6, C7, C9, C10, C11, C14  
**Archivos:** `routers/publico.py`, `main.py`, `tests/test_publico.py`, `tests/test_main_admin.py`

### Rojo

- [ ] Crear `tests/test_publico.py` con una app mínima que incluya `publico_router` y sobreescriba `get_repo`.
- [ ] Casos:
  - `GET /api/libros` devuelve solo publicados, con `id`, sin `_id` y sin `hash_texto`;
  - orden `creado` descendente y `slug` ascendente;
  - sin publicados → `[]`;
  - `GET /api/libros/{slug}` publicado → `200`, `{libro, fragmentos}` ordenados, sin `_id` ni `hash_texto`;
  - borrador → `404` con `"Libro no encontrado."`;
  - inexistente → `404` con el mismo detalle;
  - sin `X-Admin-Key` → no responde `401`;
  - publicar un borrador desde admin y verlo en `GET /api/libros`; despublicarlo y obtener `404` en el detalle público (cierra C6/C7).
- [ ] Ampliar `tests/test_main_admin.py`:
  - `main.app` expone `/api/libros` y responde sin clave;
  - admin y público comparten el repositorio inyectado.
- [ ] Ejecutar `python -m pytest tests/test_publico.py tests/test_main_admin.py -q` y confirmar el rojo.

### Verde

- [ ] Crear `routers/publico.py` con `GET /api/libros` y `GET /api/libros/{slug}`.
- [ ] Montar `publico_router` en `main.py`.
- [ ] Importar `get_repo` desde `routers.deps` en `main.py`.
- [ ] Mantener el `dependency_overrides.setdefault(get_repo, lambda: repo)` del lifespan.

### Refactor

- [ ] Revisar docstrings y nombres.
- [ ] Confirmar que no se expone `hash_texto` en público.
- [ ] Ejecutar `python -m pytest tests/test_publico.py tests/test_main_admin.py -q`.

### Criterio de aceptación

- [ ] El catálogo público solo muestra publicados.
- [ ] El detalle público no filtra la existencia de borradores.
- [ ] `main.app` monta ambos routers y comparte el repositorio.

---

## T9 — Matriz de autenticación (regresión)

**Estado:** `[ ]`  
**Cubre:** C11  
**Archivos:** `tests/test_autenticacion_endpoints.py`

### Rojo

- [ ] Crear `tests/test_autenticacion_endpoints.py` con una matriz parametrizada de todas las rutas admin:
  - `POST /api/admin/libros`
  - `PUT /api/admin/cargas/{id}/partes/{n}`
  - `GET /api/admin/cargas/{id}`
  - `POST /api/admin/cargas/{id}/finalizar`
  - `GET /api/admin/libros`
  - `GET /api/admin/libros/{slug}`
  - `PATCH /api/admin/fragmentos/{id}`
  - `POST /api/admin/libros/{slug}/publicar`
  - `POST /api/admin/libros/{slug}/despublicar`
  - `DELETE /api/admin/libros/{slug}`
- [ ] Para cada ruta: sin header → `401`; header inválido → `401`.
- [ ] Para `GET /api/libros` y `GET /api/libros/{slug}`: sin header → distinto de `401`.
- [ ] Ejecutar `python -m pytest tests/test_autenticacion_endpoints.py -q`.

**Nota de proceso:** las rutas existentes ya responden `401` por la dependencia del router; el rojo se manifiesta en las rutas nuevas antes de T4–T8. Si al escribir el test todas las rutas ya están cubiertas, documentar que el rojo no aplica porque la dependencia es heredada y el test queda como regresión.

### Verde

- [ ] Confirmar que todas las rutas nuevas heredan `dependencies=[Depends(validar_admin_key)]`.
- [ ] Si alguna ruta no lo hace, agregar la dependencia.
- [ ] No agregar autenticación a `routers/publico.py`.

### Refactor

- [ ] Parametrizar método, ruta, body y headers esperados.
- [ ] Evitar duplicar la lista de rutas en varios tests.

### Criterio de aceptación

- [ ] Ninguna ruta admin es accesible sin clave.
- [ ] Ninguna ruta pública responde `401` por falta de clave.
- [ ] La clave no aparece en respuestas ni logs.

---

## T10 — Cierre: regresión, verificación y documentación

**Estado:** `[ ]`  
**Cubre:** C13, C14  
**Archivos:** `specs/03-endpoints-backend/tasks.md`, `specs/03-endpoints-backend/verificacion.md`, `docs/prompts.md`

### Rojo

- [ ] No aplica: es una tarea de cierre. Se ejecuta después de que todas las suites nuevas estén verdes.

### Verde

- [ ] Ejecutar `python -m pytest -q` y confirmar que toda la suite pasa.
- [ ] Ejecutar `python -m pytest --durations=10 -q` y verificar que ningún test supera 2 s y la suite completa tarda menos de 5 s.
- [ ] Ejecutar `npm --prefix frontend test` como no regresión (sin cambios de frontend).
- [ ] Crear `specs/03-endpoints-backend/verificacion.md` con:
  - tabla C1–C15 → test(s) que lo cubren → estado;
  - comandos ejecutados y resultados;
  - total de tests y duración;
  - limitaciones conocidas (sin transacciones multi-colección, sin paginación, sin integración Mongo real en la suite).
- [ ] Marcar todas las tareas de este archivo como `[x]`.
- [ ] Actualizar `docs/prompts.md` con los resultados de implementación (la entrada de especificación ya queda registrada).

### Refactor

- [ ] Revisar que no haya tests lentos, duplicados o dependientes de orden.
- [ ] Revisar que no se hayan agregado secretos ni conexiones reales.
- [ ] Confirmar `git status` sin archivos temporales.

### Criterio de aceptación

- [ ] Suite completa en verde.
- [ ] Documentación de verificación completa.
- [ ] `tasks.md` y `docs/prompts.md` actualizados.
- [ ] Sin regresiones en los 136 tests existentes.

---

## Checklist de cierre de la Parte 03

- [ ] T1 — Contratos Pydantic y serialización `id`.
- [ ] T2 — `listar_libros()` en protocolo, Fake y Mongo.
- [ ] T3 — `actualizar_fragmento()` en protocolo, Fake y Mongo.
- [ ] T4 — Dependencia compartida y lectura administrativa.
- [ ] T5 — PATCH de fragmentos y versionado.
- [ ] T6 — Publicar y despublicar.
- [ ] T7 — DELETE de libro.
- [ ] T8 — Router público y montaje en `main.py`.
- [ ] T9 — Matriz de autenticación.
- [ ] T10 — Regresión, verificación y documentación.

**Criterios C1–C15 cubiertos:** `[ ]`  
**136 tests existentes sin regresión:** `[ ]`  
**Suite completa < 5 s:** `[ ]`  
**Ningún test individual > 2 s:** `[ ]`  
**Sin secretos ni conexiones reales en tests:** `[ ]`  
**`verificacion.md` creado:** `[ ]`  
**`docs/prompts.md` actualizado:** `[ ]`
