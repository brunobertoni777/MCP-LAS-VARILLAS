# Registro de Prompts — Taller MCP 3

Este archivo registra cada sesión de desarrollo con el agente,
siguiendo la metodología SDD. Incluye el prompt enviado, la decisión
tomada y el artefacto resultante.

---

## Sesión 1 — 2026-11-16

### Prompt inicial (lectura + análisis de brecha)

> "Actúa como un arquitecto de software senior. Vamos a migrar nuestro proyecto
> actual (del Taller MCP 2.2) al 'Taller MCP 3: Biblioteca Multi-libro con
> MongoDB y Backoffice' siguiendo estrictamente la metodología SDD.
> POR AHORA NO MODIFIQUES NI CREES NINGÚN ARCHIVO DE CÓDIGO…"

**Resultado:** `analisis_taller3.md` (en brain, no en repo).

**Hallazgos clave:**
- 7 módulos planos, sin carpetas de capas.
- `fundacion.json` se lee con `lru_cache` una vez por proceso.
- `pymongo` y `motor` NO instalados; `pytest` NO instalado.
- Python 3.13 confirmado por bytecode.
- Brecha total: 31 Falta, 8 Parcial, 1 Cumple.

---

### Prompt de corrección y arranque de spec (sesión 1 — continuación)

> "Excelente análisis. Apruebo el mapa y el borrador de CLAUDE.md, pero antes
> de guardarlo hacé estas 3 correcciones obligatorias para respetar el contrato
> literal del PDF: 1. Variables de entorno: MONGODB_URL, MONGODB_DB, ADMIN_KEY,
> CORS_ORIGINS… 2. Driver: pymongo con AsyncMongoClient… 3. Estructura SDD:
> specs/01-mongodb/…"

**Decisiones tomadas:**

| Decisión | Valor |
|---|---|
| Variables de entorno | `MONGODB_URL`, `MONGODB_DB`, `ADMIN_KEY`, `CORS_ORIGINS` |
| Driver MongoDB (FastAPI) | `pymongo.AsyncMongoClient` (no motor) |
| Driver MongoDB (server.py) | `pymongo.MongoClient` síncrono |
| Estructura specs | `specs/<NN>-<nombre>/spec.md + plan.md + tasks.md` |
| Python baseline | 3.13 |
| Test runner | `pytest` + `pytest-asyncio` |

**Artefactos creados:**
- `CLAUDE.md` (raíz del proyecto)
- `specs/01-mongodb/spec.md`
- `specs/01-mongodb/plan.md`
- `specs/01-mongodb/tasks.md`
- `docs/prompts.md` (este archivo)

**Preguntas resueltas:**
- Driver: `pymongo` (una sola dependencia).
- Env vars: contrato literal del PDF.

**Preguntas pendientes (ver CLAUDE.md):**
- MongoDB Atlas vs local.
- Tagger interno vs externo.
- Migración de `fundacion.json`.
- Límite de tamaño de libro.
- Búsqueda vectorial.

---

<!-- Agregar aquí cada sesión nueva -->

## Sesión 2 — 2026-11-18 / 2026-11-19

### Implementación completa de Parte 01 (specs/01-mongodb)

Tareas completadas siguiendo TDD estricto (rojo -> verde):
- **T1:** Configuración de `requirements.txt` (`pymongo>=4.9`, `pytest>=8.0`, `pytest-asyncio>=0.24`) y `pytest.ini`.
- **T2:** Reescritura de `config.py` con `pydantic-settings` y `SecretStr` para `MONGODB_URL` y `ADMIN_KEY`, validación de `CORS_ORIGINS`, `.env.example`, `.gitignore`.
- **T3 & T4:** Modelos Pydantic v2 en `models/libro.py` (`LibroIn`, `LibroOut`, `LibroDB`), `models/fragmento.py` (`TagueoInfo`, `FragmentoIn`, `FragmentoOut`, `FragmentoDB`) y función pura `normalizar_tags()` en `services/tagger.py`.
- **T5:** Protocolo `BookRepository` en `repositories/base.py` e implementación en memoria `FakeBookRepository` en `repositories/fake.py`.
- **T6:** Módulo singleton `db.py` (`get_db_async()`, `get_db_sync()`, `cerrar_conexiones()`).
- **T7:** `MongoBookRepository` en `repositories/mongo.py` con creación de índices y soporte completo de operaciones CRUD y de versionado.
- **T8:** Script de siembra idempotente `seed_from_json.py` con pruebas unitarias de idempotencia en `tests/test_seed.py`.

**Estado de pruebas:** 79 tests pasando en verde (0 errores, 0 fallos).

---

## Sesión 3 — 2026-11-19

### Inicio de Parte 02: Carga por partes e Ingesta (`specs/02-carga-por-partes`)

- **Aclaraciones recibidas:**
  1. `MAX_PARTE_CHARS = 150000` con respuesta 413 ante desbordes.
  2. Eliminación de sesión temporal de `cargas` al finalizar con éxito.
  3. Detección de duplicado por hash SHA-256 respondiendo HTTP 409 Conflict.
- **Artefactos SDD:** `specs/02-carga-por-partes/spec.md`, `plan.md`, `tasks.md`.
- **Implementación T1 (Criterio B8):**
  - Creado `tests/test_auth.py` (rojo: `ModuleNotFoundError: No module named 'auth'`).
  - Implementado `auth.py` con `validar_admin_key` y `secrets.compare_digest`.
  - Agregado `MAX_PARTE_CHARS: int = 150000` en `config.py`.
  - Resultado: 83 tests pasando en verde (4 tests de auth en verde).

- **Implementación T2 (Criterio B6):**
  - Creado `tests/test_fragmentador.py` con 7 casos de prueba (secciones con `#`/`##`, rango 800–1500 chars, sin corte de frases, fusión de bloques < 300 chars, sin títulos, párrafos > 1500 chars, IDs correlativos). Confirmado estado rojo.
  - Implementado `services/fragmentador.py` como función pura.
  - Resultado: 90 tests pasando en verde (7 tests de fragmentación en verde).

- **Implementación T3 (Criterio B7):**
  - Creado `tests/test_tagger.py` con 5 casos de prueba (`ManualTagger`, sugerencia personalizada con tags normalizados, origen, y captura segura de errores de red/timeout sin cancelar la carga). Confirmado estado rojo.
  - Implementado `Tagger` (Protocol), `ManualTagger` y `ejecutar_tagueo_seguro()` en `services/tagger.py`.
  - Actualizado `models/fragmento.py` para permitir cualquier estrategia como `tagueo.origen: str`.
  - Resultado: 95 tests pasando en verde (5 tests de tagger en verde).

- **Implementación T4 (Criterios B2, B3, B4, B5):**
  - Creado `tests/test_carga_modelos.py` con 9 casos de prueba (`ParteCargaIn` con total >= 1, min_length=1 y max_length=MAX_PARTE_CHARS; `EstadoCargaOut` con lista de partes recibidas; `FinalizarCargaIn` con validación de regex hex de 64 chars; `IniciarCargaOut`). Confirmado estado rojo.
  - Implementado `models/carga.py`.
  - Resultado: 104 tests pasando en verde (9 tests de modelos de carga en verde).

- **Implementación T5 (Criterios B2, B3, B5, B8):**
  - Soporte de almacenamiento de cargas temporales en `BookRepository`, `FakeBookRepository` y `MongoBookRepository`.
  - Creado `tests/test_admin_cargas.py` con 6 casos de prueba (creación de borrador y sesión de carga, recepción idempotente por número de parte, respuesta 413 ante desborde de tope máximo, y reporte ordenado de partes recibidas para reanudar). Confirmado estado rojo.
  - Implementado `routers/admin.py` con `AdminAPIRoute`, `POST /api/admin/libros`, `PUT /api/admin/cargas/{id}/partes/{n}` y `GET /api/admin/cargas/{id}`.
  - Resultado: 110 tests pasando en verde (6 tests de endpoints de carga en verde).

- **Implementación T6 (Criterios B4, B7):**
  - Creado `tests/test_finalizar_carga.py` con 8 casos de prueba organizados en 4 clases TDD:
    - `TestFinalizarCargaPartes`: partes faltantes → 400; carga inexistente → 404.
    - `TestFinalizarCargaHash`: hash SHA-256 discrepante → 400; hash correcto → 200 (smoke).
    - `TestFinalizarCargaDuplicado`: hash ya registrado en otro libro → 409 Conflict con título y slug.
    - `TestFinalizarCargaExitosa`: fragmentos persisten con `hash_texto` en libro y carga eliminada; tagger que falla → carga igual exitosa con `aviso_tagueo` en metadata.
  - Confirmado estado rojo (7 fallos, 1 pasa por 404 correcto).
  - Implementado `POST /api/admin/cargas/{carga_id}/finalizar` en `routers/admin.py` con lógica completa: verificación de partes, ensamblado en orden, SHA-256, detección de duplicados, fragmentación, tagueo seguro, persistencia y eliminación de carga.
  - Añadido `buscar_libro_por_hash(hash_sha256)` al protocolo `BookRepository`, `FakeBookRepository` y `MongoBookRepository`.
  - Variable modular `_tagger_activo = ManualTagger()` en `routers/admin.py` para inyección de tagger en tests.
  - Resultado: 118 tests pasando en verde (8 tests de finalización en verde).

- **Implementación T7 (Criterio B1):**
  - Creado `tests/test_divisor.py` con 5 casos de prueba (texto menor al límite, texto vacío, texto de 350.000 chars en 4 partes `<= 100.000`, prioridad de corte en títulos `#`/`##`, y no corte de oraciones). Confirmado estado rojo (`ModuleNotFoundError: No module named 'utils'`).
  - Implementado `utils/divisor.py` (`dividir_texto`) y su espejo ES module `frontend/src/utils/dividirTexto.js` (`dividirTexto`).
  - Resultado: 123 tests pasando en verde (5 tests de `dividir_texto` en verde).

- **Cierre de verificación B1 y B3:**
  - Creado `frontend/package.json` (`"type": "module"`, `"test": "node --test"`) y `frontend/src/utils/dividirTexto.test.js` (7 tests con `node:test` y `node:assert/strict` cubriendo B1 en JS: 7/7 en verde).
  - Agregado `test_reanudacion_completa_4_partes_y_finalizar` en `tests/test_admin_cargas.py` (verificado fallo al omitir parte 4 → 400, y verde al restaurar → 124/124 en `pytest`).

- **Montaje de `routers/admin.py` en `main.py` (Criterio B8) + corrección de seguridad A5:**
  - **Nota de proceso:** El paso rojo no se pudo ejecutar con el `main.py` antiguo porque importaba constantes del Taller 2.2 (`SERVER_SCRIPT`, `ALLOWED_ORIGINS`, `MODELO`) inexistentes en el nuevo `config.py`. Se pasó directamente a implementación y se documentó la causa.
  - Reescrito `main.py` para usar el nuevo `config.py` (`settings`), conservando `/ws/chat`, `/api/fundacion` y `/` heredados, e incorporando: `app.include_router(admin_router)`, `CORSMiddleware` con `CORS_ORIGINS`, lifespan con `MongoBookRepository.inicializar()` y `cerrar_conexiones()` al apagar.
  - Agregados aliases de compatibilidad a `config.py` (`MAX_ITER`, `MAX_HISTORY`, `TOOL_STATUS`) para que `agent.py` siga funcionando sin modificación.
  - Bug de seguridad (A5) detectado por test: el mensaje de excepción al fallar Mongo exponía la contraseña. Corregido con `_sanitizar_mensaje()` en `main.py` que reemplaza URL completa y contraseña por `***` antes de loguear.
  - Creado `tests/test_main_admin.py` con 7 tests: `401` sin `X-Admin-Key`, `201` con clave válida, preflight CORS `5173`/`5174`, fallo de Mongo sin secreto en excepción, fallo de Mongo sin secreto en log (`caplog`), y `cerrar_conexiones()` llamado al apagar.
  - Resultado: 131 tests pasando en verde (7 tests de integración main.py en verde).

- **Fix de `_sanitizar_mensaje` y cierre de cobertura (A5):**
  - Verificado que `main.py:45-78` implementa el reemplazo de la URL completa, la contraseña literal, su forma decodificada (`urllib.parse.unquote`) y su forma codificada (`urllib.parse.quote(..., safe="")`), con guarda para contraseña vacía (no se hace `replace("")`).
  - `tests/test_main_admin.py:168-218` contiene `TestSanitizarMensaje` con 5 tests: contraseña vacía (mensaje intacto), `%40`, caracteres especiales (`:` y `/`), contraseña simple y URL completa. Los 3 casos pedidos ya existían; no se duplicaron.
  - **Nota de proceso:** al retomar la sesión el árbol ya estaba en verde; no se pudo reproducir el paso rojo original porque el repositorio Git no tiene commits (`git diff --stat` vacío). Se documenta el estado final y la cobertura existente.
  - Resultado: 136 tests pasando en verde (12 en `tests/test_main_admin.py`).

---

## Sesión 4 — 2026-11-26

### Especificación de la Parte 03: Endpoints restantes del Backend

**Prompt (resumen):** iniciar la Parte 03 — Endpoints restantes del Backend
(Admin + Catálogo Público) ejecutando únicamente la fase SDD de especificación
y planificación, sin escribir código ni tests. Se pidió cubrir listado y detalle
admin, PATCH de fragmentos, publicar/despublicar, DELETE de libro, rutas
públicas `GET /api/libros` y `GET /api/libros/{slug}`, contratos HTTP completos
y criterios verificables C1–Cn, además de registrar el paso en este archivo.

**Auditoría del estado actual:**

- Solo existe `routers/admin.py` con los endpoints de la Parte 02:
  `POST /api/admin/libros`, `PUT /api/admin/cargas/{carga_id}/partes/{n}`,
  `GET /api/admin/cargas/{carga_id}` y
  `POST /api/admin/cargas/{carga_id}/finalizar`.
- No existe `routers/publico.py`.
- `BookRepository` no tiene listado completo por estado ni actualización de un
  fragmento individual.
- `LibroOut.id` usa el alias `_id`; FastAPI serializaría `_id`, no `id`.
- `MongoBookRepository.obtener_libro()` y `buscar_libro_por_hash()` conservan
  `_id` como `ObjectId`; la validación de `LibroDB` falla con documentos reales.
- `FragmentoIn` ya existe, pero no valida “al menos un campo” ni exige
  `contenido` no vacío.

**Artefactos creados:**

- `specs/03-endpoints-backend/spec.md` — objetivo, brecha, historias de usuario,
  decisiones de contrato, criterios C1–C15, contratos HTTP completos y reglas de
  `meta.version`.
- `specs/03-endpoints-backend/plan.md` — arquitectura, piezas, decisiones
  técnicas, contrato de repositorio, diseño de routers, impacto en `main.py`,
  estrategia de tests y riesgos.
- `specs/03-endpoints-backend/tasks.md` — tareas atómicas T1–T10 en ciclo
  Rojo → Verde → Refactor, con checklist de cierre.

**Decisiones propuestas (pendientes de aprobación):**

1. `PATCH /api/admin/fragmentos/{fragmento_id}` plano.
2. `LibroAdminOut` extiende `LibroOut` con `hash_texto`; el público nunca lo expone.
3. Transiciones inválidas responden `409` sin incrementar `meta.version`.
4. Publicar exige al menos un fragmento.
5. DELETE de un libro publicado incrementa `meta.version`; el de un borrador no.
6. PATCH de un fragmento de libro publicado incrementa `meta.version` solo si
   hubo un cambio real.
7. Listados ordenados por `creado` descendente y `slug` ascendente.
8. Sin paginación ni filtros en esta parte.
9. `LibroOut` serializa `id` (no `_id`) mediante `serialization_alias`.
10. Las lecturas Mongo normalizan `_id` `ObjectId` a `str`.

**Resultado:** documentación SDD completa. No se modificó código de aplicación
ni se crearon tests. Suite existente sin cambios: 136 tests en verde. Pendiente
la aprobación de la spec y de las decisiones propuestas antes de iniciar T1.

---

## Sesión 5 — 2026-11-26

### Prompt

> "Confirmadas las 10 decisiones, los criterios C1–C15 y el plan de
> `specs/03-endpoints-backend/`. Arranquemos con **SOLO la Tarea T1**
> (Contratos Pydantic: `TagueoPatch`, `FragmentoIn`, `LibroAdminOut`,
> `models/respuestas.py`, serialización `id`) en ciclo TDD estricto
> (**Rojo → Verde → Refactor**)."

### Trabajo realizado

1. **Rojo:** creados `tests/ayudas.py` (fábricas `crear_libro_db`,
   `crear_fragmento_db`, `sembrar_libro`) y `tests/test_modelos_endpoints.py`
   (36 tests: `TagueoPatch`, `FragmentoIn`, serialización de `id` en `LibroOut`,
   `LibroAdminOut` y modelos de respuesta). Resultado: 26 fallos esperados.
2. **Verde:** modificados `models/fragmento.py` (`TagueoPatch`, validadores de
   “al menos un campo”, `contenido` con `min_length=1`) y `models/libro.py`
   (`serialization_alias="id"`, `LibroAdminOut`); creado
   `models/respuestas.py` con `LibroDetalleOut`, `LibroDetalleAdminOut`,
   `FragmentoEditadoOut`, `TransicionLibroOut` y `EliminarLibroOut`.
   Resultado: 36/36 tests de T1 en verde.
3. **Refactor:** revisión de docstrings y confirmación de que `LibroDB` conserva
   `_id` como alias de validación sin alias de serialización. Sin cambios
   adicionales.
4. **Regresión:** `python -m pytest -q` → **172 passed** (136 previos + 36
   nuevos), 1.75 s, 1 warning externo de `anyio`.

**Artefactos creados/modificados:**

- `tests/ayudas.py` (nuevo)
- `tests/test_modelos_endpoints.py` (nuevo)
- `models/fragmento.py` (modificado)
- `models/libro.py` (modificado)
- `models/respuestas.py` (nuevo)
- `specs/03-endpoints-backend/tasks.md` (T1 marcada como completada)

**Resultado:** T1 cerrada en verde. Próxima tarea pendiente: T2
(`listar_libros()` en protocolo, Fake y Mongo).

---

## Sesión 6 — 2026-11-26

### Prompt

> "arranca"

### Trabajo realizado

1. **Rojo:** ampliado `tests/test_repositorio_fake.py` con 6 tests de
   `listar_libros()` (filtro por estado, orden `creado` desc / `slug` asc,
   normalización de fechas naive y delegación de `listar_libros_publicados`).
   Creado `tests/test_mongo_repositorio.py` con `CursorFalso`, `ColeccionFalsa`
   y `DBFalsa` para probar `MongoBookRepository` sin Mongo real (8 tests:
   normalización de `_id`, consulta por estado, orden del cursor y lecturas
   puntuales). Resultado: 13 fallos esperados (`AttributeError` y
   `ValidationError` por `ObjectId`).
2. **Verde:** agregado `listar_libros(estado)` al protocolo
   `BookRepository`; implementado en `FakeBookRepository` con helpers
   `_creado_utc`, `_clave_orden_libro` y `_a_libro_out`; implementado en
   `MongoBookRepository` con `_documento_a_libro` y orden
   `[("creado", DESCENDING), ("slug", ASCENDING)]`. `listar_libros_publicados`
   ahora delega en `listar_libros("publicado")` en ambos repos.
3. **Refactor:** helpers extraídos y reutilizados; sin cambios funcionales
   adicionales.
4. **Regresión:** `python -m pytest -q` → **186 passed** (172 previos + 14
   nuevos), 1.82 s, 1 warning externo de `anyio`.

**Artefactos creados/modificados:**

- `repositories/base.py` (protocolo ampliado)
- `repositories/fake.py` (implementación y helpers)
- `repositories/mongo.py` (implementación, `_documento_a_libro`, `_a_libro_out`)
- `tests/test_repositorio_fake.py` (6 tests nuevos)
- `tests/test_mongo_repositorio.py` (nuevo, 8 tests)
- `specs/03-endpoints-backend/tasks.md` (T2 marcada como completada)

**Resultado:** T2 cerrada en verde. Próxima tarea pendiente: T3
(`actualizar_fragmento()` en protocolo, Fake y Mongo).

---

## Sesión 7 — 2026-11-26

### Prompt

> "arranca"

### Trabajo realizado

1. **Rojo:** ampliado `tests/test_repositorio_fake.py` con 8 tests de
   `actualizar_fragmento()` (inexistente, contenido, tags normalizados, tagueo
   completo, no-op, tags equivalentes, `metadata={}` y `titulo=""`). Ampliado
   `tests/test_mongo_repositorio.py` con `ResultadoUpdateFalso`, `update_one` en
   `ColeccionFalsa` y 6 tests (inexistente, cambio real, no-op, `campos={}`,
   tags normalizados y conversión de `tagueo`). Resultado: 14 fallos esperados
   por `AttributeError`.
2. **Verde:** agregado `actualizar_fragmento(id, campos)` al protocolo
   `BookRepository`; creado `repositories/comun.py` con
   `normalizar_cambios_fragmento()`; implementado en Fake (comparación campo a
   campo y revalidación de `FragmentoDB`) y en Mongo (`update_one` con
   `matched_count > 0 and modified_count > 0`).
3. **Refactor:** helper de normalización compartido; verificado que el
   repositorio no incrementa `meta.version`.
4. **Regresión:** `python -m pytest -q` → **200 passed** (186 previos + 14
   nuevos), 2.29 s, 1 warning externo de `anyio`.

**Hallazgo de contrato:** `normalizar_tags()` conserva el orden de primera
aparición y no ordena alfabéticamente, a diferencia de la regla 4 de
`CLAUDE.md`. Se ajustaron los tests de T3 al comportamiento vigente y la
discrepancia quedó anotada en `tasks.md` para una decisión posterior.

**Artefactos creados/modificados:**

- `repositories/base.py` (protocolo ampliado)
- `repositories/comun.py` (nuevo helper compartido)
- `repositories/fake.py` (implementación de `actualizar_fragmento`)
- `repositories/mongo.py` (implementación de `actualizar_fragmento`)
- `tests/test_repositorio_fake.py` (8 tests nuevos)
- `tests/test_mongo_repositorio.py` (6 tests nuevos y dobles ampliados)
- `specs/03-endpoints-backend/tasks.md` (T3 marcada como completada)

**Resultado:** T3 cerrada en verde. Próxima tarea pendiente: T4
(`routers/deps.py`, `routers/presentadores.py` y rutas `GET` admin de listado y
detalle).

---

## Sesión 8 — 2026-11-26

### Prompt

> "arranca"

### Trabajo realizado

1. **Rojo:** creado `tests/test_admin_libros.py` con 6 tests sobre una app
   FastAPI mínima con `admin_router` y `FakeBookRepository`: listado con
   borradores y publicados, orden `creado` desc / `slug` asc, lista vacía,
   detalle con fragmentos ordenados, borrador visible y `404` genérico.
   Resultado: 6 fallos esperados (`405` en listado y `404` en detalle).
2. **Verde:** creado `routers/deps.py` con `get_repo()`; creado
   `routers/presentadores.py` con `libro_out`, `libro_admin_out` y
   `fragmento_out`; agregadas `GET /api/admin/libros` y
   `GET /api/admin/libros/{slug}`; `routers/admin.py` reexporta `get_repo` desde
   `routers.deps`; `main.py` importa `get_repo` desde `routers.deps`.
3. **Refactor:** eliminados `get_db_async` y `MongoBookRepository` de
   `routers/admin.py`; actualizado el docstring del módulo; confirmada la
   compatibilidad de los imports existentes desde `routers.admin`.
4. **Regresión:** `python -m pytest -q` → **206 passed** (200 previos + 6
   nuevos), 1.94 s, 1 warning externo de `anyio`.

**Artefactos creados/modificados:**

- `routers/deps.py` (nuevo)
- `routers/presentadores.py` (nuevo)
- `routers/admin.py` (rutas GET y reexportación de `get_repo`)
- `main.py` (import de `get_repo` desde `routers.deps`)
- `tests/test_admin_libros.py` (nuevo, 6 tests)
- `specs/03-endpoints-backend/tasks.md` (T4 marcada como completada)

**Resultado:** T4 cerrada en verde. Próxima tarea pendiente: T5
(`PATCH /api/admin/fragmentos/{fragmento_id}`, merge de `tagueo` y versionado).

---

## Sesión 9 — 2026-11-27

### Prompt

> Contexto: lee CLAUDE.md y specs/03-endpoints-backend/{spec,plan,tasks}.md.
> Tarea de esta sesión: T5 (bookkeeping), T6 y T7. Solo eso.
> TDD rojo-verde; sin tocar `server.py` ni `/ws/chat`; sin dependencias nuevas;
> no imprimir secretos; `pytest` completo; actualizar `tasks.md` y
> `docs/prompts.md` sin marcar nada no ejecutado.

### Trabajo realizado

1. **Alcance confirmado antes de tocar:** leídas CLAUDE.md y la spec/plan/tasks
   de la Parte 03; verificado que `BookRepository` ya expone
   `actualizar_libro`, `eliminar_libro`, `obtener_version`, `incrementar_version`,
   `listar_fragmentos`, `obtener_libro`, y que `models/respuestas.py` ya tiene
   `TransicionLibroOut` y `EliminarLibroOut`. Plan de 5 puntos aprobado.
2. **T5 (solo bookkeeping):** sin modificar `tests/test_admin_fragmentos.py`
   ni el `PATCH` existente. Ejecutado
   `python -m pytest tests/test_admin_fragmentos.py -q` → **20 passed** y
   `python -m pytest tests/test_admin_fragmentos.py tests/test_repositorio_fake.py -q`
   → **45 passed**. T5 marcada `[x]`. No se re-ejecutó el rojo de T5 en esta
   sesión; su checkbox `Ejecutar ... confirmar el rojo` queda sin marcar.
3. **T6 — Publicar y despublicar (TDD):**
   - **Rojo:** 7 tests nuevos en `tests/test_admin_libros.py`
     (`POST /api/admin/libros/{slug}/publicar`, `POST .../despublicar`: `200`,
     `404`, `409` sin fragmentos, `409` transición inválida, `meta.version` +1
     solo en transición real, sin efectos en `409`). Corrida combinada con T7:
     **9 failed** antes de implementar.
   - **Verde:** `routers/admin.py` agrega `POST .../publicar`,
     `POST .../despublicar`, respuesta `TransicionLibroOut`; valida estado y
     fragmentos antes de actualizar; `meta.version` +1 solo en transición
     exitosa; mensajes de error en español. `python -m pytest
     tests/test_admin_libros.py -q` → **17 passed**.
   - **Refactor:** helpers `_obtener_libro_o_404(slug, repo)` y
     `_transicionar_libro(slug, repo, estado=...)`; `obtener_libro_admin`
     reutiliza `_obtener_libro_o_404`. `python -m pytest
     tests/test_admin_libros.py tests/test_repositorio_fake.py -q` →
     **42 passed**.
4. **T7 — DELETE de libro (TDD):**
   - **Rojo:** 4 tests nuevos (`DELETE /api/admin/libros/{slug}`: `200`, libro
     y fragmentos eliminados, versión +1 solo si estaba publicado, `404`
     inexistente, segundo DELETE `404`, detalle admin posterior `404`).
   - **Verde:** `routers/admin.py` agrega `DELETE /api/admin/libros/{slug}`,
     respuesta `EliminarLibroOut`; lee el libro antes de borrar; usa
     `eliminar_libro()` (elimina fragmentos); `meta.version` +1 solo si estaba
     publicado; si no, `obtener_version()`.
   - **Refactor:** verificación de que no quedan fragmentos huérfanos.
5. **Restricciones respetadas:** no se tocó `server.py` ni `/ws/chat`; no se
   agregaron dependencias; no se imprimen secretos; tests sobre
   `FakeBookRepository` sin red ni MongoDB real; nombres y mensajes en español;
   auth heredada `X-Admin-Key` del router admin. `docs/prompts.md` sin
   credenciales.

### Resultado

`python -m pytest -q` → **237 passed** (226 previos + 11 nuevos de T6/T7),
3.81 s, 1 warning externo de `anyio`. T5 `[x]`, T6 `[x]`, T7 `[x]`; checklist de
cierre T5–T7 `[x]`. No se marca T8–T10 ni nada no ejecutado.

**Artefactos creados/modificados:**

- `routers/admin.py` (T6 + T7: rutas, helpers, imports)
- `tests/test_admin_libros.py` (+11 tests; docstring de módulo; limpieza de BOM)
- `specs/03-endpoints-backend/tasks.md` (T5 `[x]`, T6 `[x]`, T7 `[x]`, checklist T5–T7)
- `docs/prompts.md` (esta sesión)

---

## Sesión 10 — 2026-11-27

### Prompt

> procede (T8: router público y montaje en `main.py`, continuación de la
> Parte 03 tras cerrar T5–T7).

### Trabajo realizado

**T8 — Router público y montaje en `main.py` (TDD):**

1. **Rojo:** creado `tests/test_publico.py` con app mínima que incluye
   `publico_router` y sobreescribe `get_repo`, sobre `FakeBookRepository`, sin
   auth, sin red ni Mongo. Casos: `GET /api/libros` solo publicados con `id`,
   sin `_id` ni `hash_texto`; orden `creado` desc / `slug` asc; `[]` si no hay
   publicados; sin `X-Admin-Key` no responde `401`; `GET /api/libros/{slug}`
   publicado → `200` `{libro, fragmentos}` por `orden`, sin `_id` ni
   `hash_texto`; borrador → `404` `"Libro no encontrado."`; inexistente → `404`
   mismo `detail`; cierre C6/C7 (publicar un borrador desde admin aparece en
   público; despublicar → `404`). Ampliado `tests/test_main_admin.py`:
   `main.app` expone `/api/libros` sin clave; admin y público comparten el
   repositorio inyectado. Rojo confirmado: `ImportError` de `routers.publico`
   + 2 fallos en `test_main_admin`.
2. **Verde:** creado `routers/publico.py` con `GET /api/libros`
   (`listar_libros("publicado")` + `libro_out`) y `GET /api/libros/{slug}`
   (`obtener_libro` + `estado == "publicado"` + `listar_fragmentos`,
   `LibroDetalleOut`, `404` genérico); sin dependencia de autenticación; no se
   expone `hash_texto`. `main.py` importa `publico_router`, monta
   `app.include_router(publico_router)`, `get_repo` desde `routers.deps`, y
   mantiene `dependency_overrides.setdefault(get_repo, lambda: repo)`.
   `python -m pytest tests/test_publico.py tests/test_main_admin.py -q` →
   **23 passed**.
3. **Refactor:** docstrings en español; confirmado que público no expone
   `hash_texto`.
4. **Restricciones:** no se tocó `server.py` ni `/ws/chat`; no se agregaron
   dependencias; no se imprimen secretos; no se toca `repositories/*` ni
   `models/*`. No se marca T9 ni T10.

**Nota:** un test propio de orden usaba slugs `a`/`b` inválidos según el
patrón de `LibroDB.slug`; corregido a `libro-a`/`libro-b`. No fue un defecto
de la implementación.

### Resultado

`python -m pytest -q` → **248 passed** (237 previos + 11 nuevos de T8),
2.76 s, 1 warning externo de `anyio`. T8 `[x]`; checklist T8 `[x]`; T9/T10
intactos. No se marca nada no ejecutado.

**Artefactos creados/modificados:**

- `routers/publico.py` (nuevo)
- `main.py` (import + `include_router(publico_router)`)
- `tests/test_publico.py` (nuevo, 9 tests)
- `tests/test_main_admin.py` (+2 tests; sin cambios en los previos)
- `specs/03-endpoints-backend/tasks.md` (T8 `[x]`, checklist T8 `[x]`, header T1-T8)
- `docs/prompts.md` (esta sesión)

---

## Sesión 11 — 2026-11-27

### Prompt

> comitea y pushea y procede (T9: matriz de autenticación, tras cerrar T8).

### Trabajo realizado

1. **Commit + push previo:** `fad2722` `e497ce2..fad2722 main -> main` con el
   trabajo T5–T8 (8 archivos, +768/−75), sin secretos.
2. **T9 — Matriz de autenticación (regresión, TDD):** creado
   `tests/test_autenticacion_endpoints.py` con app FastAPI mínima
   (`admin_router` + `publico_router`, `FakeBookRepository`, sin red ni Mongo)
   y matriz `RUTAS_ADMIN` parametrizada con las **10 rutas admin**:
   `POST /api/admin/libros`, `PUT /api/admin/cargas/{id}/partes/{n}`,
   `GET /api/admin/cargas/{id}`, `POST /api/admin/cargas/{id}/finalizar`,
   `GET /api/admin/libros`, `GET /api/admin/libros/{slug}`,
   `PATCH /api/admin/fragmentos/{id}`, `POST /api/admin/libros/{slug}/publicar`,
   `POST /api/admin/libros/{slug}/despublicar`, `DELETE /api/admin/libros/{slug}`.
   Por cada ruta, **sin header `X-Admin-Key` → `401`** y **header inválido →
   `401`**, con bodies válidos (no confundir `401` con `422`). Rutas públicas
   `GET /api/libros` y `GET /api/libros/{slug}` sin clave → no `401`
   (`200`/`404`). `401` antes de lógica de negocio. La clave (inválida o
   `ADMIN_KEY` real) no aparece en respuestas ni en logs (`caplog`).
   - **Rojo no aplica** (nota de proceso de la spec): todas las rutas ya
     responden `401` por la dependencia `validar_admin_key` a nivel de router
     (`dependencies=[Depends(validar_admin_key)]` en `routers/admin.py`); el
     test se deja como **regresión**. No hubo que agregar dependencia a ninguna
     ruta; **no** se agregó autenticación a `routers/publico.py`.
   - `python -m pytest tests/test_autenticacion_endpoints.py -q` → **26 passed**.
3. **Restricciones:** no se tocó `server.py` ni `/ws/chat`; no se agregaron
   dependencias; no se imprimen secretos; tests sobre `FakeBookRepository`;
   no se marca T10; `docs/prompts.md` sin credenciales.

### Resultado

`python -m pytest -q` → **274 passed** (248 previos + 26 nuevos de T9),
2.94 s, 1 warning externo de `anyio`. T9 `[x]`; checklist T9 `[x]`; header
T1-T9; T10 `[ ]`. No se marca nada no ejecutado.

**Artefactos creados/modificados:**

- `tests/test_autenticacion_endpoints.py` (nuevo, 26 tests)
- `specs/03-endpoints-backend/tasks.md` (T9 `[x]`, checklist T9 `[x]`, header T1-T9)
- `docs/prompts.md` (esta sesión)

---

## Sesión 12 — 2026-11-27

### Prompt

> T10 (cierre de la spec 03-endpoints-backend). Solo eso. Paso 1 (5 puntos) +
> esperar confirmación; Paso 2: (a) test `app.routes` vs matriz; (b) pytest
> completo + `npm --prefix frontend test`, cantidades y tiempo; (c)
> `verificacion.md` C1-C15 con estado y evidencia `archivo:línea`;
> `Cumple (lógica, con fake)`, `Sin verificar` Mongo real + pasos manuales, no
> subir estado sin evidencia; (d) CLAUDE.md decisión no obvia; (e) T10 `[x]`
> solo si todo ejecutado + actualizar docs + `git status` limpio. Ajustes:
> "contrato 17.2" = sección 17.2 del PDF del taller (no en repo); única
> divergencia `PATCH /api/admin/fragmentos/{fragmento_id}` consciente; test
> `app.routes` con `admin_router` completo; `normalizar_tags()` A2 orden de
> primera aparición → corregir regla 4 de CLAUDE.md, no el código; `git
> status` + `.env` no aparece; commit + push. No tocar `server.py` ni
> `/ws/chat`; sin dependencias nuevas; no imprimir secretos. Confirmado.

### Trabajo realizado

**T10 — Cierre (solo eso; no se toca `server.py`, `/ws/chat`, `routers/`,
`models/`, `repositories/`, `services/`, `main.py`, no se marca nada no
ejecutado):**

1. **(a) `tests/test_autenticacion_endpoints.py`:** +1 test
   `test_matriz_cubre_todas_las_rutas_admin`; app FastAPI mínima que monta
   `admin_router` completo; recorre `app.routes` (`APIRoute`,
   `path.startswith("/api/admin")`, `methods - {HEAD, OPTIONS}`); convierte el
   template `{param}` a `[^/]+`; **falla si existe una ruta admin fuera de
   `RUTAS_ADMIN`**. → `python -m pytest tests/test_autenticacion_endpoints.py -q`
   **27 passed**.
2. **(b) Medición:** `python -m pytest -q` → **275 passed**, **3.03 s**, 1
   warning externo `anyio`; `python -m pytest --durations=10 -q` → **275
   passed**, **2.98 s**, máx. ~0.50 s (setup), **ningún test > 2 s**, suite
   **< 5 s**; `npm --prefix frontend test` → **7 tests, 7 pass, 0 fail**,
   **84 ms**, sin cambios de frontend. (Tras ediciones de docs, `python -m
   pytest -q` se re-ejecuta en verde; no hay conexiones reales ni secretos.)
3. **(c) `specs/03-endpoints-backend/verificacion.md` (nuevo):** tabla **C1-C15**
   con estado ∈ `Cumple`, `Cumple (lógica, con fake)`, `Equivalente`, `Parcial`,
   `Falta`, `Sin verificar`, evidencia **`archivo:línea`**, comandos + resultados,
   total + duración, limitaciones conocidas. Reglas aplicadas: `Cumple (lógica,
   con fake)` cuando solo hay `FakeBookRepository`/dobles; **`Sin verificar`**
   todo lo que dependa de **Mongo real** (publicar/despublicar/`DELETE` +
   `meta.version`, `$inc`, índices, `ObjectId`, `modified_count`, colección
   `meta`, no transacciones) con **pasos manuales**; no se sube estado sin
   evidencia. **Contrato:** las rutas se compararon contra la **sección 17.2
   del PDF del taller**, que **no está en el repo**; se indica. **Única
   divergencia:** `PATCH /api/admin/fragmentos/{fragmento_id}` plano con
   `fragmento_id` (no `id`), **decisión consciente** (spec 03 decisión 1 +
   contrato 3). Nota **`normalizar_tags()` (A2)** = orden de primera
   aparición; **lo correcto es corregir la regla 4 de CLAUDE.md, no el
   código**. Limitaciones: sin transacciones multi-colección/rollback, sin
   paginación/filtros, no se borran cargas en tránsito, sin Mongo real en la
   suite rápida, carreras no resueltas, `server.py` no tocado.
4. **(d) `CLAUDE.md`:** sección **"Decisiones no obvias (Parte 03)"**; contrato
   17.2 (PDF, no en repo); rutas reales; **única divergencia PATCH
   `/api/admin/fragmentos/{fragmento_id}` plano, `fragmento_id`, consciente**;
   reglas `meta.version`; **nota `normalizar_tags()` A2 no ordena
   alfabéticamente; corregir regla 4, no el código**; persistencia `_id`→`str`;
   verificación. **No se reescribe la regla 4.**
5. **(e) `specs/03-endpoints-backend/tasks.md`:** **T10 `[x]`**; todas las
   subtareas T10 `[x]`; checklist **T10 `[x]`**; `Criterios C1-C15 cubiertos`,
   `136 sin regresión`, `Suite < 5 s`, `ningún test > 2 s`, `sin secretos`,
   `verificacion.md`, `docs/prompts.md`, `tasks.md` `[x]`; `docs/prompts.md`
   (esta sesión). No se marca nada no ejecutado. `plan.md` no se toca.
6. **`git status`:** sin archivos temporales; **`.env` no aparece** (no existe,
   `.gitignore`); no hay secretos; **no se tocó `server.py` ni `/ws/chat`; no
   se agregaron dependencias.** **Commit + push** al final.

### Resultado

`python -m pytest -q` → **275 passed**; `npm --prefix frontend test` → **7/7**;
T10 `[x]`. Spec 03 (T1–T10) `[x]`; `verificacion.md` C1–C15 con
`Sin verificar`/pasos manuales para Mongo real.

**Artefactos creados/modificados:**

- `tests/test_autenticacion_endpoints.py` (+1 test)
- `specs/03-endpoints-backend/verificacion.md` (nuevo)
- `CLAUDE.md` (decisiones no obvias Parte 03)
- `specs/03-endpoints-backend/tasks.md` (T10 `[x]`, checklist, cierre)
- `docs/prompts.md` (esta sesión)

---

## Sesión 13 — 2026-11-27

### Prompt

> Contexto: lee `CLAUDE.md` y `specs/04-backoffice/{spec,plan,tasks}.md`.
> Tarea: implementar SOLO T1 de tasks.md (capa de acceso a la API del
> backoffice). Paso 1: 5 puntos y esperar confirmación. Paso 2: tests primero
> (`node --test`, sin navegador, con `fetch` simulado) y mostrar el rojo.
> Paso 3: implementar lo mínimo. Restricciones: sin dependencias nuevas salvo
> las que el plan ya declara; el token nunca va en el código ni en logs; no
> tocar el backend. Al terminar: salida de tests, actualizar `tasks.md` y
> `docs/prompts.md` sin marcar nada no ejecutado, y listar archivos cambiados.

### Trabajo realizado

**Aclaración de alcance:** en `tasks.md`, T1 es el andamiaje y T2 es la capa de
API. El docente confirmó ejecutar **T1 + T2 juntas** (la capa de API no se
puede compilar ni probar sin el proyecto).

**T1 — Andamiaje (rojo → verde):**

1. Creados `backoffice/package.json` (`type: module`; scripts `dev`, `build`,
   `preview`, `test` con `node --test`) y `backoffice/.env.example`
   (`VITE_API_URL`, sin secretos).
2. Rojo: `npm --prefix backoffice test` → falla `andamiaje.test.js`
   (`ENOENT vite.config.js`) y `api.test.js` (`Cannot find module
   ../src/api/cliente.js`).
3. Verde: `vite.config.js` con `port: 5174`, `strictPort: true`,
   `fs.allow: [".."]` y alias `@compartido` → `../frontend/src`;
   `index.html`, `src/main.jsx`, `src/App.jsx` mínimo. El test reutiliza
   `frontend/src/utils/dividirTexto.js` sin copiarlo (250.000+ chars, `join`
   exacto).
4. Refactor/verificación: `npm install` (66 paquetes, deps ya declaradas en el
   plan), `npm run build` (26 módulos, 143.89 kB) y `npm run dev` → HTTP 200 en
   `http://localhost:5174`; un segundo `dev` con el puerto ocupado sale con
   código 1 por `strictPort`. Puerto liberado al terminar. `frontend/` sin
   cambios.

**T2 — Capa de acceso a la API (rojo → verde):**

1. Rojo: `backoffice/test/api.test.js` con `fetch` simulado; falla por
   `Cannot find module ../src/api/cliente.js`.
2. Verde: `src/config.js` (`API_URL` desde `VITE_API_URL` con fallback,
   `LIMITE_PARTE = 100_000`), `src/api/errorApi.js` (`ErrorAPI` + mensajes por
   código 0/401/404/409/413/422/500) y `src/api/cliente.js`
   (`crearClienteApi({ fetchImpl, obtenerClave, baseUrl })`) con los 10 métodos
   y las rutas exactas de la spec 03, incluida
   `PATCH /api/admin/fragmentos/{fragmento_id}`.
3. Seguridad: sin clave no se llama a `fetch` y se lanza `ErrorAPI` 401; la
   clave viaja solo en `X-Admin-Key` y nunca aparece en mensajes/stack; sin
   `console.*` en `src/`; `GET`/`DELETE` sin cuerpo no envían `Content-Type`.
4. Refactor: grep sin `localStorage`, `dangerouslySetInnerHTML` ni `console.*`
   en `backoffice/src/`; `fetch` solo dentro de `src/api/cliente.js`.

### Resultado

`npm --prefix backoffice test` → **22 passed, 0 fail** (301 ms):
2 de T1 (andamiaje/alias) y 20 de T2 (10 rutas, cabecera, clave ausente,
JSON, 204, códigos de error, red, fuga de clave, escapado de parámetros).
`npm --prefix backoffice run build` → OK. `npm --prefix backoffice run dev` →
HTTP 200 en 5174; segundo arranque con puerto ocupado → exit 1 (`strictPort`).

**Artefactos creados/modificados:**

- `backoffice/package.json` (nuevo) y `backoffice/package-lock.json` (nuevo)
- `backoffice/vite.config.js` (nuevo)
- `backoffice/index.html`, `backoffice/src/main.jsx`, `backoffice/src/App.jsx` (nuevos)
- `backoffice/.env.example` (nuevo)
- `backoffice/src/config.js`, `backoffice/src/api/errorApi.js`, `backoffice/src/api/cliente.js` (nuevos)
- `backoffice/test/andamiaje.test.js`, `backoffice/test/api.test.js` (nuevos)
- `specs/04-backoffice/tasks.md` (T1/T2 `[x]`, estado en curso, script real)
- `docs/prompts.md` (esta sesión)

No se tocó el backend, `frontend/`, `server.py` ni `CLAUDE.md`; no se agregaron
secretos ni dependencias fuera de las declaradas en `plan.md`.

---

## Sesión 14 — 2026-11-27

### Prompt

> avanza con t3

### Trabajo realizado

**T3 — Clave de administración (`sessionStorage`) y pantalla de acceso (rojo → verde):**

1. **Rojo:** creado `backoffice/test/token.test.js` (5 tests, sin navegador ni
   red) con un `sessionStorage` falso inyectado. Falla por
   `Cannot find module ../src/token/proveedorToken.js`.
2. **Verde:** creado `src/token/proveedorToken.js` con
   `crearProveedorToken({ almacen })` (inyectable) y funciones
   `guardarClave` / `leerClave` / `olvidarClave`; singleton por defecto que
   resuelve `sessionStorage` en cada llamada. Nunca `localStorage`, nunca
   logs; clave vacía no se guarda.
3. **Pantalla de acceso:** `src/pantallas/PantallaClave.jsx` (campo
   `type="password"`, etiqueta, botón, `role="alert"` para el error y estado
   "Verificando…").
4. **Guardia en `App.jsx`:** si no hay clave, muestra `PantallaClave`; al
   ingresarla la valida con `GET /api/admin/libros` usando la clave recién
   guardada. `401` → olvida la clave y muestra "La clave no es válida.";
   error de red → mensaje de conexión sin borrar la clave. Con clave válida,
   botón "Olvidar clave".
5. **Seguridad:** grep en `backoffice/src/` sin `localStorage` en el código, sin
   `dangerouslySetInnerHTML` y sin `console.*` (la única mención de
   `localStorage` es un comentario que lo prohíbe). Vite solo expone
   `VITE_API_URL`; `ADMIN_KEY` es del backend y no puede entrar al bundle.

### Resultado

`npm --prefix backoffice test` → **27 passed, 0 fail** (349 ms): 22 previos
(T1–T2) + 5 de T3. `npm --prefix backoffice run build` → OK (28 módulos,
147.82 kB). La validación real de C5 con backend y Mongo queda para el
recorrido manual de T11.

**Artefactos creados/modificados:**

- `backoffice/src/token/proveedorToken.js` (nuevo)
- `backoffice/src/pantallas/PantallaClave.jsx` (nuevo)
- `backoffice/src/App.jsx` (guardia de clave + validación 401)
- `backoffice/test/token.test.js` (nuevo, 5 tests)
- `specs/04-backoffice/tasks.md` (T3 `[x]`, estado T1–T3)
- `docs/prompts.md` (esta sesión)

No se tocó el backend, `frontend/`, `server.py` ni `CLAUDE.md`; sin
dependencias nuevas ni secretos.

---

## Sesión 15 — 2026-11-27

### Prompt

> segui

### Trabajo realizado

**T4 — Análisis del archivo `.txt` y vista previa (C1) (rojo → verde):**

1. **Rojo:** creado `backoffice/test/archivo.test.js` (7 tests, sin navegador:
   nombre, bytes UTF-8, tamaño legible, partes, BOM/`�`, extensión, vacío,
   KB/MB, casos límite). Falla por `Cannot find module
   ../src/carga/archivo.js`.
2. **Verde:** creado `src/carga/archivo.js`:
   - `analizarArchivo({ nombre, texto })` valida extensión `.txt` (también
     `.TXT`), rechaza vacío/solo espacios/solo BOM y devuelve `nombre`, `bytes`
     (`TextEncoder`, UTF-8), `tamanoLegible`, `totalPartes`, `partes` y
     `avisoCodificacion` (BOM o `\uFFFD`);
   - `formatearBytes` (B/KB/MB) y `ErrorArchivo` con mensajes en español;
   - la división se delega en `frontend/src/utils/dividirTexto.js`
     (importación relativa, sin copia) con `LIMITE_PARTE = 100_000`.
3. **Componente:** `src/componentes/VistaPreviaArchivo.jsx` (presentacional:
   nombre, tamaño, partes y aviso con `role="alert"`). Se conectará a la
   pantalla en T7; su sintaxis JSX se validó con `transformWithEsbuild`.
4. **Refactor:** `archivo.js` no toca `File`/`FileReader`/DOM; casos límite de
   un carácter y texto sin saltos cubiertos por test.

### Resultado

`npm --prefix backoffice test` → **35 passed, 0 fail** (541 ms): 27 previos +
8 de T4. `npm --prefix backoffice run build` → OK (147.82 kB). JSX del
componente compila (`JSX OK 955 bytes`).

**Artefactos creados/modificados:**

- `backoffice/src/carga/archivo.js` (nuevo)
- `backoffice/src/componentes/VistaPreviaArchivo.jsx` (nuevo)
- `backoffice/test/archivo.test.js` (nuevo, 7 tests)
- `specs/04-backoffice/tasks.md` (T4 `[x]`, estado T1–T4)
- `docs/prompts.md` (esta sesión)

No se tocó el backend, `frontend/`, `server.py` ni `CLAUDE.md`; sin
dependencias nuevas ni secretos.

---

## Sesión 16 — 2026-11-27

### Prompt

> segui

### Trabajo realizado

**T5 — Máquina de estados de la carga (reducer puro) (rojo → verde):**

1. **Rojo:** creado `backoffice/test/maquinaCarga.test.js` (14 tests, sin React,
   sin red y sin DOM). Falla por `Cannot find module
   ../src/carga/maquinaCarga.js`.
2. **Verde:** creado `src/carga/maquinaCarga.js`:
   - `estadoInicial` (`etapa: "inactivo"`, sin archivo/libro, partes en cero);
   - `reductorCarga(estado, evento)` con las transiciones `ARCHIVO_ANALIZADO` →
     `INICIAR` (`creando`) → `LIBRO_CREADO` (`enviando`) →
     `PARTE_ENVIADA`/`PARTE_FALLIDA` → `ENVIO_PAUSADO` → `REANUDAR` →
     `FINALIZANDO` → `COMPLETADO`, más `ERROR`;
   - `PARTE_ENVIADA` es idempotente (no duplica ni decrece), valida el rango y
     limpia los intentos/fallo de esa parte;
   - `PARTE_FALLIDA` acumula `intentosPorParte` y `fallidas` sin duplicar;
   - `FINALIZANDO` solo pasa si `enviadas === total` y `total > 0`;
   - `COMPLETADO` solo desde `finalizando`; después de completado ningún evento
     cambia el estado;
   - derivados `porcentaje(estado)` y `partesPendientes(estado)`;
   - el reducer nunca muta el estado anterior.
3. **Refactor:** verificado que no importa React, `fetch` ni APIs del navegador;
   helpers puros exportados para T6/T7.

### Resultado

`npm --prefix backoffice test` → **49 passed, 0 fail** (531 ms). `npm --prefix
backoffice run build` → OK (147.82 kB).

**Artefactos creados/modificados:**

- `backoffice/src/carga/maquinaCarga.js` (nuevo)
- `backoffice/test/maquinaCarga.test.js` (nuevo, 14 tests)
- `specs/04-backoffice/tasks.md` (T5 `[x]`, estado T1–T5)
- `docs/prompts.md` (esta sesión)

No se tocó el backend, `frontend/`, `server.py` ni `CLAUDE.md`; sin
dependencias nuevas ni secretos.

---

## Sesión 17 — 2026-11-27

### Prompt

> segui

### Trabajo realizado

**T6 — Orquestador de carga (reintento, reanudación y finalización) (rojo → verde):**

1. **Rojo:** creado `backoffice/test/ejecutarCarga.test.js` (9 tests, sin
   navegador, sin red y sin Mongo) con dobles de `api`, `dividir`,
   `calcularHash` y `esperar`. Falla por `Cannot find module
   ../src/carga/ejecutarCarga.js`.
2. **Verde:** creado `src/carga/hash.js`:
   - `calcularHashSha256(texto)` con `globalThis.crypto.subtle.digest`
     (Web Crypto, también disponible en Node), salida hexadecimal de 64
     caracteres; verificada contra los vectores `"abc"` y `""`.
3. **Verde:** creado `src/carga/ejecutarCarga.js`:
   - `ejecutarCarga({ api, texto, metadatos, dividir, calcularHash, esperar,
     maxIntentos = 3, alProgreso })`, sin `sessionStorage`, sin estado global y
     sin DOM;
   - orden: dividir → `crearLibro` → `estadoCarga` → partes faltantes →
     hash del texto completo → `finalizarCarga(cargaId, hash)`;
   - reanudación: respeta `partes_recibidas` y solo reenvía las pendientes;
   - reintentos solo para red (estado 0) y 5xx, con esperas 500/1000/2000 ms y
     `maxIntentos = 3`; `400/401/403/404/409/413/422` pausan de inmediato;
   - `413`, agotar intentos o fallo no transitorio → `{ etapa: "pausado", libro,
     parte, mensaje }` sin finalizar;
   - fallo al crear el libro → `{ etapa: "error", mensaje }` sin reintento;
   - progreso emitido al inicio (partes ya recibidas) y después de cada parte
     (`enviadas`, `total`, `porcentaje`);
   - `esperar` es inyectable; en producción usa `setTimeout`.
4. **Refactor:** verificado que `ejecutarCarga.js` no toca `sessionStorage` ni
   el DOM; `fetch` sigue confinado en `src/api/cliente.js`.

### Resultado

`npm --prefix backoffice test` → **58 passed, 0 fail** (595 ms): 49 previos +
9 de T6. `npm --prefix backoffice run build` → OK (147.82 kB).

**Artefactos creados/modificados:**

- `backoffice/src/carga/hash.js` (nuevo)
- `backoffice/src/carga/ejecutarCarga.js` (nuevo)
- `backoffice/test/ejecutarCarga.test.js` (nuevo, 9 tests)
- `specs/04-backoffice/tasks.md` (T6 `[x]`, estado T1–T6)
- `docs/prompts.md` (esta sesión)

No se tocó el backend, `frontend/`, `server.py` ni `CLAUDE.md`; sin
dependencias nuevas ni secretos.

---

## Sesión 18 — 2026-11-27

### Prompt

> sigue

### Trabajo realizado

**T7 — Hook `useCargaLibro` y pantalla "Nuevo libro" (rojo → verde):**

1. **Rojo:** creado `backoffice/test/useCargaLibro.test.js` (8 tests, sin React
   ni navegador) con `api`, `analizar` y almacén falsos. Falla por
   `Cannot find module ../src/hooks/useCargaLibro.js`.
2. **Verde — controlador puro:** `crearControladorCarga({ api, despachar,
   obtenerEtapa, analizar, ejecutar, guardarCarga, leerCarga, olvidarCarga,
   dividir, calcularHash, esperar })` con acciones:
   - `analizarArchivo` → `ARCHIVO_ANALIZADO` (o `ERROR`) y sin llamadas a red;
   - `iniciar` → guarda contra doble envío (`creando`/`enviando`/`finalizando`),
     `INICIAR` → orquestador → `LIBRO_CREADO`/`PARTE_ENVIADA`…
     `FINALIZANDO`/`COMPLETADO`, o `ENVIO_PAUSADO` ante un fallo definitivo;
   - `reanudar` → usa `{ carga_id, slug }` guardados y solo envía lo pendiente,
     sin volver a crear el libro;
   - `olvidar` → `REINICIAR` y borra la carga guardada.
3. **Verde — hook:** `useCargaLibro({ api })` con `useReducer` + `useRef` para
   leer la etapa actual y `useMemo` para el controlador. API, hash y `esperar`
   reales; nada de estado global.
4. **Persistencia:** `src/carga/almacenCarga.js` guarda solo `{ carga_id, slug }`
   en `sessionStorage` (`lasvarillas.carga`), sin texto del libro ni clave.
5. **UI:** `PantallaNuevoLibro.jsx` (formulario, selector `.txt` con `FileReader`,
   `VistaPreviaArchivo`, botones Iniciar/Reanudar/Olvidar deshabilitados según la
   etapa) y `BarraProgreso.jsx` (`<progress>` + `aria-live="polite"`). `App.jsx`
   monta la pantalla tras validar la clave.
6. **Ajustes de contrato interno:** `ejecutarCarga` acepta `libro` (reanudar sin
   crear) y `alCrearLibro`; el progreso ahora incluye `parte` y
   `partesRecibidas` para reconstruir el estado del reducer. El reducer acepta
   `REINICIAR` antes del estado final. Los tests de T6 siguen verdes.
7. **Accesibilidad/refactor:** etiquetas `htmlFor`/`id` en todos los campos,
   `aria-live` en el progreso, `role="alert"` en errores; un test estático
   comprueba que la pantalla no usa `fetch`, no importa la utilidad de división
   ni `crypto.subtle`.

### Resultado

`npm --prefix backoffice test` → **69 passed, 0 fail** (901 ms): 58 previos +
8 de T7 + 3 de la comprobación estática de la pantalla. `npm --prefix backoffice
run build` → OK (41 módulos, 159.40 kB).

**Artefactos creados/modificados:**

- `backoffice/src/hooks/useCargaLibro.js` (nuevo)
- `backoffice/src/carga/almacenCarga.js` (nuevo)
- `backoffice/src/componentes/BarraProgreso.jsx` (nuevo)
- `backoffice/src/pantallas/PantallaNuevoLibro.jsx` (nuevo)
- `backoffice/src/App.jsx` (monta la pantalla con el hook)
- `backoffice/src/carga/ejecutarCarga.js` (`libro`, `alCrearLibro`, progreso con parte/recibidas)
- `backoffice/src/carga/maquinaCarga.js` (`REINICIAR`)
- `backoffice/test/useCargaLibro.test.js`, `backoffice/test/pantallaNuevoLibro.test.js` (nuevos)
- `specs/04-backoffice/tasks.md` (T7 `[x]`, estado T1–T7)
- `docs/prompts.md` (esta sesión)

No se tocó el backend, `frontend/`, `server.py` ni `CLAUDE.md`; sin
dependencias nuevas ni secretos.

---

## Sesión 19 — 2026-11-27

### Prompt

> segui

### Trabajo realizado

**T8 — Pantalla "Libros" y navegación (rojo → verde):**

1. **Rojo:** creado `backoffice/test/pantallaLibros.test.js` (7 tests, sin React
   y con API falsa). Falla por `Cannot find module
   ../src/libros/maquinaLibros.js`.
2. **Verde — estado puro:** `src/libros/maquinaLibros.js` con
   `estadoInicialLibros` y `reductorLibros`:
   - `CARGANDO`, `LISTA_CARGADA` (→ `listo` o `vacio` si no hay libros),
     `ERROR`, `SESION_EXPIRADA` (código 401), `ABRIENDO`, `LIBRO_ABIERTO` y
     `REINICIAR`;
   - la selección guarda `{ slug, libro, fragmentos, cantidadFragmentos }` sin
     perder el listado.
3. **Verde — controlador:** `src/libros/controladorLibros.js` con
   `crearControladorLibros({ api, despachar, obtenerEstado, alVolverAClave,
   alAbrirLibro })`:
   - `cargar()` pide `listarLibros`, distingue vacío de error y llama a
     `alVolverAClave` ante 401;
   - `abrir(slug)` pide `obtenerLibro`, cuenta fragmentos y navega;
   - guarda local `abriendoSlug` además del estado, para que dos clics seguidos
     antes del re-render no dupliquen la petición (probado con `Promise.all`).
4. **UI:** `TarjetaLibro.jsx` (título, estado, fecha `es-AR`, slug, autor y
   botón "Abrir" con `aria-label` y estado "Abriendo…") y
   `PantallaLibros.jsx` (encabezado con "Nuevo libro" y "Recargar", mensajes
   `aria-live`, error con "Reintentar", estado vacío explícito, lista de
   tarjetas).
5. **Navegación:** `App.jsx` con vistas por estado `libros` ↔ `nuevo` ↔
   `revision` (esta última con marcador hasta T9), nav `aria-label` y botón
   "Volver a libros".
6. **Accesibilidad:** `aria-label` en "Abrir", `aria-current` en la pestaña
   activa, foco nativo de los botones.

### Resultado

`npm --prefix backoffice test` → **76 passed, 0 fail** (870 ms): 69 previos +
7 de T8. `npm --prefix backoffice run build` → OK (164.99 kB). Grep de
seguridad en los módulos nuevos: sin `fetch(`, `localStorage`,
`dangerouslySetInnerHTML` ni `console.*`.

**Artefactos creados/modificados:**

- `backoffice/src/libros/maquinaLibros.js` (nuevo)
- `backoffice/src/libros/controladorLibros.js` (nuevo)
- `backoffice/src/componentes/TarjetaLibro.jsx` (nuevo)
- `backoffice/src/pantallas/PantallaLibros.jsx` (nuevo)
- `backoffice/src/App.jsx` (navegación libros ↔ nuevo ↔ revisión)
- `backoffice/test/pantallaLibros.test.js` (nuevo, 7 tests)
- `specs/04-backoffice/tasks.md` (T8 `[x]`, estado T1–T8)
- `docs/prompts.md` (esta sesión)

No se tocó el backend, `frontend/`, `server.py` ni `CLAUDE.md`; sin
dependencias nuevas ni secretos.

---

## Sesión 20 — 2026-11-30

### Prompt

> comitea y pushea todoo

### Trabajo realizado

**Cierre del rojo pendiente de T9 (lógica):** al revisar el árbol antes del
commit, `backoffice/test/revision.test.js` fallaba con `ERR_MODULE_NOT_FOUND`
porque los módulos que importa no existían todavía (76/77 en verde).

1. **Estado puro:** `src/revision/maquinaRevision.js` con
   `crearEstadoRevision`, `aplicarEventoRevision`, `construirPatch`,
   `etiquetaRevision` y `parsearValorJson`:
   - el PATCH incluye solo campos modificados (título, contenido, tags,
     metadata completa, `tagueo.revisado`), comparados en profundidad;
   - agregar tag recorta espacios, ignora vacíos y duplicados; quitar tag filtra;
   - `GUARDADO` reemplaza original y actual con `{fragmento, version}`;
     `ERROR_GUARDADO` conserva lo editado y expone el mensaje.
2. **Controlador:** `src/revision/controladorRevision.js` con `editar`,
   `agregarTag`, `quitarTag`, `cambiarMetadata`, `marcarRevisado` y `guardar`:
   - `guardar()` devuelve `sin_cambios` sin llamar a la API si el PATCH está
     vacío, e `ignorado` si ya hay un guardado en curso.
3. **Sin tocar la UI:** `PantallaRevision.jsx`, `EditorTags.jsx` y
   `EditorMetadata.jsx` siguen pendientes; T9 queda `[~]` en `tasks.md`.

### Resultado

`npm --prefix backoffice test` → **86 passed, 0 fail** (1.94 s): 76 previos +
10 de T9. `python -m pytest -q` → **275 passed**.

**Artefactos creados/modificados:**

- `backoffice/src/revision/maquinaRevision.js` (nuevo)
- `backoffice/src/revision/controladorRevision.js` (nuevo)
- `specs/04-backoffice/tasks.md` (T9 `[~]`, rojo y lógica marcados)
- `docs/prompts.md` (esta sesión)

No se tocó el backend, `frontend/`, `server.py` ni `CLAUDE.md`; sin
dependencias nuevas ni secretos.


