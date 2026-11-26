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
