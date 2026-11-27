# Verificación — Spec 03: Endpoints restantes del Backend
# Taller MCP 3 · Las Varillas Digital

**Fecha:** 2026-11-27
**Tarea:** T10 — cierre de la Parte 03
**Suite backend:** `python -m pytest -q` → **275 passed** (3.03 s); `python -m pytest --durations=10 -q` → **275 passed** (2.98 s)
**Frontend (no regresión):** `npm --prefix frontend test` → **7 tests, 7 pass, 0 fail** (84 ms); sin cambios de frontend
**Sin secretos / sin conexiones reales:** tests sobre `FakeBookRepository` y dobles `CursorFalso`/`ColeccionFalsa`; `ADMIN_KEY`/`MONGODB_URL` solo de test vía `tests/conftest.py`; `.env` no está en el repo
**Rendimiento (C14):** suite completa < 5 s; ningún test individual > 2 s (máx. ~0.50 s de *setup* en `tests/test_main_admin.py::test_main_admin_sin_key_retorna_401`); no se reportan tests lentos

---

## Contrato de referencia

- Las rutas se compararon contra la **sección 17.2 del PDF del taller**
  (tabla de contratos de la Parte 03). **Esa sección no está en el repo**;
  aquí solo hay `CLAUDE.md`, `specs/03-endpoints-backend/*` y el código.
- Además se verificó contra `specs/03-endpoints-backend/spec.md` ("Contratos
  HTTP", numerados 1–8; "Decisiones de contrato"; "Reglas de meta.version"),
  `CLAUDE.md` ("Contrato de nombres"; "Flujo de publicación") y la tabla 17.2
  descrita por el usuario.
- **Única divergencia declarada:** `PATCH /api/admin/fragmentos/{fragmento_id}`
  es un PATCH **plano**, no anidado bajo `/api/admin/libros/{slug}/...`, y el
  parámetro se llama `fragmento_id` (no `id`). **Decisión consciente** ya
  registrada en `specs/03-endpoints-backend/spec.md` ("Decisiones propuestas a
  confirmar" #1; contrato 3) y reflejada en `CLAUDE.md`.
- `POST /api/admin/cargas/{carga_id}/finalizar`, `PUT /api/admin/cargas/{carga_id}/partes/{n}`
  usan `carga_id` (CLAUDE.md lo exige). `GET /api/admin/libros/{slug}` y rutas
  públicas usan `slug`. `LibroOut` serializa `id`, nunca `_id`.

---

## Estado por criterio

Vocabulario: `Cumple`, `Cumple (lógica, con fake)`, `Equivalente`, `Parcial`,
`Falta`, `Sin verificar`. **No se sube ningún estado sin evidencia.**
`Cumple (lógica, con fake)` = verificado con `FakeBookRepository` (y dobles de
Mongo); la parte que dependa de **Mongo real** se marca `Sin verificar` con
pasos manuales. Evidencia en formato `archivo:línea`.

| Criterio | Estado | Evidencia | Notas / Mongo real |
|---|---|---|---|
| **C1** Listado administrativo completo (`GET /api/admin/libros`, incl. borradores, `hash_texto`, `id` no `_id`, `creado` desc + `slug` asc, `401`) | Cumple (lógica, con fake) | `routers/admin.py:86-92`; `routers/presentadores.py`; `tests/test_admin_libros.py:42`, `tests/test_admin_libros.py:72`, `tests/test_admin_libros.py:115`; `tests/test_autenticacion_endpoints.py:85`; `repositories/fake.py:70-76`; `repositories/mongo.py:80-83`; `models/libro.py:41` | Orden en Mongo verificado con `ColeccionFalsa`. **Mongo real: Sin verificar** (ver pasos manuales). |
| **C2** Detalle administrativo con fragmentos (`{libro, fragmentos}`, `orden` asc, `404`, borrador visible, `401`) | Cumple (lógica, con fake) | `routers/admin.py:105-119`; `repositories/base.py:46` (`listar_fragmentos`); `tests/test_admin_libros.py:127`, `tests/test_admin_libros.py:161`, `tests/test_admin_libros.py:175`; `tests/test_autenticacion_endpoints.py:85` | **Mongo real: Sin verificar**. |
| **C3** PATCH de contenido y validaciones (`200` `{fragmento, version}`, `404`, `422` body vacío/`contenido=""`/tipo inválido, `401`) | Cumple (lógica, con fake) | `routers/admin.py:121-164`; `models/fragmento.py:31` (`FragmentoIn`, `min_length=1`, ≥1 campo); `tests/test_admin_fragmentos.py:51`, `tests/test_admin_fragmentos.py:226`, `tests/test_admin_fragmentos.py:240`, `tests/test_admin_fragmentos.py:258`, `tests/test_admin_fragmentos.py:268`, `tests/test_admin_fragmentos.py:296`; `tests/test_modelos_endpoints.py` | `422` lo emite Pydantic/FastAPI. **Mongo real: Sin verificar**. |
| **C4** PATCH de tags, metadata, título, sección y `tagueo` (merge parcial; `origen="manual"` si hay tags; `{}` vs vacío) | Cumple (lógica, con fake) | `routers/admin.py:70-83` (`_construir_campos_patch`); `models/fragmento.py:19` (`TagueoPatch`); `services/tagger.py:29` (`normalizar_tags`); `repositories/comun.py:10`; `tests/test_admin_fragmentos.py:66`, `tests/test_admin_fragmentos.py:83`, `tests/test_admin_fragmentos.py:96`, `tests/test_admin_fragmentos.py:107`, `tests/test_admin_fragmentos.py:118`, `tests/test_admin_fragmentos.py:140`, `tests/test_admin_fragmentos.py:153`, `tests/test_admin_fragmentos.py:166`, `tests/test_admin_fragmentos.py:278`; `tests/test_tagger.py` | Ver nota `normalizar_tags`. **Mongo real: Sin verificar**. |
| **C5** `meta.version` en PATCH (+1 exacto si publicado + cambio real; no-op/borrador no incrementa) | Cumple (lógica, con fake) | `routers/admin.py:147-152`; `tests/test_admin_fragmentos.py:188`, `tests/test_admin_fragmentos.py:200`, `tests/test_admin_fragmentos.py:212`; `repositories/fake.py:160-178` (no-op) | **Mongo real: Sin verificar** (`modified_count`, `$inc`, `meta`). Ver pasos manuales. |
| **C6** Publicar libro (`POST .../publicar`, `200 {ok, slug, estado:"publicado", version}`, +1, `404`, `409` ya publicado, `409` sin fragmentos, `401`; aparece en `GET /api/libros`) | Cumple (lógica, con fake) | `routers/admin.py:179-200`; `_transicionar_libro` `routers/admin.py:167-176`; `models/respuestas.py:32`; `tests/test_admin_libros.py:186`, `tests/test_admin_libros.py:209`, `tests/test_admin_libros.py:226`, `tests/test_admin_libros.py:239`; `tests/test_publico.py:193`; `tests/test_autenticacion_endpoints.py` | **Mongo real: Sin verificar** (transición + `$inc` atómico; sin transacción multi-colección, spec §Decisión 10). |
| **C7** Despublicar libro (`POST .../despublicar`, `200 estado:"borrador"`, +1, `404`, `409` ya borrador, `401`; desaparece de público, `404`) | Cumple (lógica, con fake) | `routers/admin.py:202-216`; `tests/test_admin_libros.py:252`, `tests/test_admin_libros.py:271`, `tests/test_admin_libros.py:284`; `tests/test_publico.py:193`; `tests/test_autenticacion_endpoints.py` | **Mongo real: Sin verificar**. |
| **C8** Eliminar libro (`DELETE`, `200 {ok, slug, version}`, libro + fragmentos, +1 si estaba publicado, no si borrador, `404`, `401`; sin huérfanos; sesiones de carga no se borran) | Cumple (lógica, con fake) | `routers/admin.py:218-233`; `repositories/fake.py:122-127`; `repositories/mongo.py:120-126`; `tests/test_admin_libros.py:297`, `tests/test_admin_libros.py:320`, `tests/test_admin_libros.py:339`, `tests/test_admin_libros.py:350`; `tests/test_autenticacion_endpoints.py` | Limitación conocida: cargas en tránsito asociadas no se eliminan (spec §Fuera de alcance). **Mongo real: Sin verificar**. |
| **C9** Catálogo público (`GET /api/libros` sin auth, solo `publicado`, `LibroOut`, sin `hash_texto`, `creado` desc + `slug` asc, `[]`) | Cumple (lógica, con fake) | `routers/publico.py:24-31`; `tests/test_publico.py:45`, `tests/test_publico.py:67`, `tests/test_publico.py:114`, `tests/test_publico.py:125`; `repositories/base.py:25`; `tests/test_mongo_repositorio.py:246`, `tests/test_mongo_repositorio.py:258`; `tests/test_autenticacion_endpoints.py:138`; `main.py` (`include_router(publico_router)`) | **Mongo real: Sin verificar**. |
| **C10** Detalle público (`GET /api/libros/{slug}`, `{libro, fragmentos}` `orden` asc, sin `hash_texto`/`_id`, `404` genérico `"Libro no encontrado."` para borrador e inexistente, sin auth) | Cumple (lógica, con fake) | `routers/publico.py:33-49`; `models/respuestas.py:14`; `tests/test_publico.py:136`, `tests/test_publico.py:160`, `tests/test_publico.py:171`, `tests/test_publico.py:181`; `tests/test_autenticacion_endpoints.py:138` | **Mongo real: Sin verificar**. |
| **C11** Frontera de autenticación (toda `/api/admin/*` `401` antes de lógica sin clave/clave inválida; público sin `401`; clave no en respuestas ni logs) | Cumple | `auth.py` (`validar_admin_key`, `secrets.compare_digest`); `routers/admin.py:66`; `tests/test_autenticacion_endpoints.py:85`, `tests/test_autenticacion_endpoints.py:92`, `tests/test_autenticacion_endpoints.py:98`, `tests/test_autenticacion_endpoints.py:110`, `tests/test_autenticacion_endpoints.py:138`, `tests/test_autenticacion_endpoints.py:153`, `tests/test_autenticacion_endpoints.py:163`, `tests/test_main_admin.py`; `tests/test_auth.py`; `tests/test_main_admin.py` (A5 sanitización) | Matriz parametrizada + `test_matriz_cubre_todas_las_rutas_admin` recorre `app.routes`. |
| **C12** Contrato de repositorio (`listar_libros(estado=None)`, `actualizar_fragmento(id, campos)->bool`, Fake + Mongo, tags normalizados, `True` solo si cambió, no incrementa versión, protocolo) | Cumple (lógica, con fake) | `repositories/base.py:18`, `repositories/base.py:58`; `repositories/fake.py:70`, `repositories/fake.py:160`; `repositories/mongo.py:80`, `repositories/mongo.py:152`; `repositories/comun.py:10`; `tests/test_protocolo.py:12`, `tests/test_protocolo.py:18`; `tests/test_mongo_repositorio.py:275-330`; `tests/test_repositorio_fake.py` | Integración Mongo real fuera de la suite rápida (spec C12). **Mongo real: Sin verificar**. |
| **C13** Invariantes `meta.version` (empieza 0, no decrece, +1 por operación que afecta catálogo público; no-op/rechazo/borrador no incrementan; `obtener_version`, `incrementar_version` atómico) | Cumple (lógica, con fake) | `repositories/base.py:73`, `repositories/base.py:77`; `repositories/mongo.py:183-188` (`$inc`); `routers/admin.py:149-152`, `routers/admin.py:175`, `routers/admin.py:230-232`; `tests/test_admin_fragmentos.py:188-212`; `tests/test_admin_libros.py:186-350`; `specs/03-endpoints-backend/spec.md` ("Reglas de meta.version") | Sin transacciones multi-colección (spec §Decisión 10). **Atomicidad `$inc` y colección `meta` real: Sin verificar**. Ver pasos manuales. |
| **C14** No regresión y tests rápidos (sin red/Mongo, DI, `FakeBookRepository`, <5 s, ningún test >2 s, sin secretos, verde antes de commit) | Cumple | `python -m pytest -q` **275 passed** 3.03 s; `python -m pytest --durations=10 -q` **275 passed** 2.98 s, máx. 0.50 s; `npm --prefix frontend test` **7/7** 84 ms; baseline 136 sin regresión (solo se agregaron tests; `tests/`, `CLAUDE.md`, sin secretos); `tests/conftest.py` | Medido en esta sesión. Frontend no se modificó. |
| **C15** Lecturas Mongo compatibles con `_id` `ObjectId` (`_id`→`str`, `obtener_libro`, `listar_libros`, `buscar_libro_por_hash`, sin exponer `ObjectId`, `listar_libros_publicados`→`listar_libros("publicado")`, verificado con dobles sin red) | Cumple (con dobles); Mongo real Sin verificar | `repositories/mongo.py:24-29` (`_documento_a_libro`); `repositories/mongo.py:80`, `repositories/mongo.py:90`, `repositories/mongo.py:223`; `repositories/mongo.py:90-93`; `tests/test_mongo_repositorio.py:162`, `tests/test_mongo_repositorio.py:222`, `tests/test_mongo_repositorio.py:233`, `tests/test_mongo_repositorio.py:246`, `tests/test_mongo_repositorio.py:258`; `tests/test_mongo_repositorio.py` (`CursorFalso`/`ColeccionFalsa`) | **Mongo real `ObjectId`: Sin verificar**; pasos manuales. |

---

## Nota sobre `normalizar_tags()` (criterio A2) y regla 4 de CLAUDE.md

- El **criterio A2** de la especificación espera **orden de primera aparición**
  para `normalizar_tags()`. Verificado en `services/tagger.py:29` y
  `tests/test_tagger.py`.
- `CLAUDE.md` (regla 4 de "Normalización de tags") dice que los tags se
  **ordenan alfabéticamente**. **Hay una discrepancia documental.**
- **Lo correcto es corregir la regla 4 de `CLAUDE.md`, no el código.** El
  código y los tests están alineados con A2; cambiar `normalizar_tags()` para
  ordenar alfabéticamente rompería tests y el criterio. También se nota en
  `specs/03-endpoints-backend/tasks.md` (nota T3).
- Anotado como decisión no obvia en `CLAUDE.md`. (Esta sesión **no** reescribe
  la regla 4; solo registra la corrección pendiente.)

---

## Limitaciones conocidas

- **Sin transacciones multi-colección / rollback distribuido.** Se actualiza el
  libro/fragmento y luego se incrementa `meta.version`; si el incremento falla,
  `500`, sin revertir (spec §Decisión 10; `routers/admin.py`).
- **Sin paginación ni filtros por query** en listados (spec §Fuera de alcance).
- **No se eliminan sesiones de carga en tránsito** al borrar un libro (spec §Fuera de alcance).
- **Sin integración Mongo real en la suite rápida.** `MongoBookRepository` se
  prueba con `CursorFalso`/`ColeccionFalsa`; todo lo que dependa de **Mongo
  real** queda `Sin verificar` (ver pasos manuales). No hay tests
  `@pytest.mark.integration` activos.
- **Carreras (read-modify-write)** entre lectura y escritura no se resuelven
  (spec; `$inc` es atómico para `meta.version`, el resto no).
- **`normalizar_tags()` no ordena alfabéticamente** (A2); corregir la regla 4
  de `CLAUDE.md`, no el código.
- **`server.py` (MCP) no se toca**; `meta.version` queda listo para que el
  servidor MCP recargue en su próximo ciclo (CLAUDE.md), sin verificar aquí.
- **Backoffice** no se construye en esta parte; frontends quedan para después.
- **Única divergencia de contrato** vs 17.2/tabla de la spec: `PATCH
  /api/admin/fragmentos/{fragmento_id}` plano con `fragmento_id` (decisión
  consciente).

---

## Pasos manuales para verificar contra Mongo real (`Sin verificar`)

No forman parte de la suite rápida. Requieren MongoDB real, `.env` con
`MONGODB_URL`, `MONGODB_DB`, `ADMIN_KEY`, y **no** imprimir secretos.

1. **Arranque y seed:** levantar Mongo (`docker run -d --name mongo-lv -p 27017:27017 mongo:7`),
   `python seed_from_json.py`, `uvicorn main:app --host 127.0.0.1 --port 8000`.
   Verificar log `✓ MongoDB conectado` (sin URI). `MONGODB_URL` inválida →
   `RuntimeError` nombrando `MONGODB_URL` sin contraseña (C14/A5).
2. **C1/C2/C9/C10 reales:** `GET /api/admin/libros`, `GET /api/admin/libros/{slug}`
   (con `X-Admin-Key`) y `GET /api/libros`, `GET /api/libros/{slug}`; comprobar
   `id` no `_id`, sin `hash_texto` público, orden `creado` desc + `slug` asc,
   `ObjectId`→`str` (C15), `404` genérico. Índices de `repositories/mongo.py:inicializar`
   (`slug` único, `estado`, `id` único, `libro_slug`, `orden`, `tags`, `meta.version`)
   presentes en la base real.
3. **C5/C13 publicar (C6):** tomar un borrador con ≥1 fragmento; `POST
   /api/admin/libros/{slug}/publicar`; verificar `estado=publicado`, `meta.version`
   +1 **exacto** (`db.meta.find()`), `GET /api/libros` lo muestra; repetir →
   `409` sin incremento; borrador sin fragmentos → `409`; `404` inexistente.
4. **C7 despublicar:** `POST .../despublicar`; `meta.version` +1; desaparece de
   público; `404` público; `409` si ya borrador.
5. **C8 borrar (C13):** `DELETE /api/admin/libros/{slug}`; verificar
   `db.libros` sin el slug, `db.fragmentos` sin `libro_slug` (sin huérfanos),
   `meta.version` +1 solo si estaba publicado; `404` segundo DELETE; **no**
   verificar sesiones de carga (fuera de alcance).
6. **C5 PATCH reales:** `PATCH /api/admin/fragmentos/{fragmento_id}` sobre
   libro publicado; verificar cambio real → `meta.version` +1; no-op → sin
   cambio; `modified_count=0` (`repositories/mongo.py:152-158`); tags
   normalizados; `tagueo` merge; **orden de primera aparición** (A2).
7. **C13 atomicidad:** verificar `$inc: {version: 1}` (`repositories/mongo.py:183-188`)
   en colección `meta`; `meta.version` empieza en 0 y no decrece; revisar logs
   (no aparecen `ADMIN_KEY` ni `MONGODB_URL`).
8. **C12/C15 Mongo real:** `listar_libros`, `actualizar_fragmento`,
   `eliminar_libro`, `obtener_libro`, `buscar_libro_por_hash`,
   `listar_libros_publicados` contra documentos reales con `_id` `ObjectId`.
9. Re-ejecutar `python -m pytest -q` (sin estos pasos manuales no cambia; la
   suite rápida no usa Mongo real).

---

## Comandos ejecutados y resultados (T10)

```bash
python -m pytest -q                      # 275 passed, 3.03 s, 1 warning externo anyio
python -m pytest --durations=10 -q       # 275 passed, 2.98 s; máx. ~0.50 s (setup)
npm --prefix frontend test               # 7 tests, 7 pass, 0 fail, 84 ms
pytest tests/ -v                         # verde (CLAUDE.md) — equivalente a python -m pytest
```

1 warning inofensivo externo: `PytestRemovedIn10Warning` (`anyio` `CallSpec2`
→ `CallSpec`, pytest 10); no es código del proyecto. No se agregaron
dependencias; no se tocó `server.py` ni `/ws/chat`.
