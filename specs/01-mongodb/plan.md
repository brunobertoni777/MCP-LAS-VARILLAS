# plan.md — Parte 01: Base de Datos MongoDB
# Taller MCP 3 · Las Varillas Digital

**Derivado de:** `specs/01-mongodb/spec.md`  
**Estado:** BORRADOR — pendiente de aprobación  

---

## Resumen de fases

```
Fase 1: Modelos Pydantic (LibroIn/Out/DB, FragmentoIn/Out/DB, TagueoInfo)
   ↓
Fase 2: normalizar_tags() en services/tagger.py + tests
   ↓
Fase 3: BookRepository (protocolo) + FakeBookRepository + tests unitarios
   ↓
Fase 4: db.py (singleton AsyncMongoClient / MongoClient síncrono)
   ↓
Fase 5: MongoBookRepository con índices
   ↓
Fase 6: seed_from_json.py idempotente
   ↓
Fase 7: config.py actualizado (MONGODB_URL, MONGODB_DB, ADMIN_KEY, CORS_ORIGINS)
   ↓
Fase 8: requirements.txt actualizado (pymongo, pytest, pytest-asyncio)
```

Cada fase tiene sus propios tests que deben estar en verde antes de
pasar a la siguiente.

---

## Fase 1 — Modelos Pydantic

**Archivos a crear:**
- `models/libro.py`
- `models/fragmento.py`

**Qué se crea:**

| Modelo | Archivo | Descripción |
|---|---|---|
| `LibroIn` | `models/libro.py` | Entrada del POST admin; valida slug, titulo, autor, anio, fuente_tipo |
| `LibroOut` | `models/libro.py` | Salida pública; excluye hash_texto |
| `LibroDB` | `models/libro.py` | Representación completa interna |
| `TagueoInfo` | `models/fragmento.py` | Sub-modelo: origen + revisado |
| `FragmentoIn` | `models/fragmento.py` | Entrada para PATCH; todos los campos opcionales |
| `FragmentoOut` | `models/fragmento.py` | Salida pública; excluye _id y libro_id |
| `FragmentoDB` | `models/fragmento.py` | Representación interna completa |

**Decisiones de diseño:**

- Usar `model_config = ConfigDict(populate_by_name=True)` para serializar `_id` como `id` en los modelos que lo necesiten.
- El campo `_id` de Mongo se mapea como `id: str` en los modelos `Out`.
- `anio` se valida con `Annotated[int, Field(ge=1800, le=2100)]`.
- `fuente_tipo` y `estado` usan `Literal[...]` de `typing`.
- `creado` es `datetime` con default `datetime.utcnow` en `LibroDB`.

**Tests en `tests/test_modelos.py`:**
- Validación de `slug` inválido (con espacios, mayúsculas, caracteres especiales).
- Validación de `anio` fuera de rango.
- Serialización roundtrip de `LibroDB` → dict → `LibroDB`.
- `TagueoInfo` default.

---

## Fase 2 — `normalizar_tags()`

**Archivo a crear:** `services/tagger.py`

**Función:** `normalizar_tags(tags: list[str]) -> list[str]`

**Tests en `tests/test_modelos.py`** (sección tags):

| Entrada | Salida esperada |
|---|---|
| `["Rubén Arce", "1903", "rubén arce"]` | `["1903", "ruben arce"]` |
| `["Las Varillas", "las varillas", "LAS VARILLAS"]` | `["las varillas"]` |
| `["", "   ", "tag"]` | `["tag"]` |
| `[]` | `[]` |
| `["Ñoño", "nono"]` | `["nono", "nono"]` → deduplicado → `["nono"]` |

---

## Fase 3 — `BookRepository` + `FakeBookRepository`

**Archivos a crear:**
- `repositories/base.py`
- `repositories/fake.py`

**Tests en `tests/test_repositorio_fake.py`:**

Cada test crea una instancia `FakeBookRepository()` fresh.

| Test | Qué verifica |
|---|---|
| `test_crear_y_listar_libro` | crear libro borrador → no aparece en `listar_libros_publicados` |
| `test_publicar_libro` | actualizar estado → aparece en `listar_libros_publicados` |
| `test_obtener_libro_inexistente` | devuelve `None` |
| `test_eliminar_libro_elimina_fragmentos` | `eliminar_libro` borra fragmentos asociados |
| `test_guardar_fragmentos_normaliza_tags` | los tags se guardan normalizados |
| `test_buscar_por_tags_filtra_por_libro` | `buscar_por_tags` con `libro_slug` solo devuelve de ese libro |
| `test_buscar_por_tags_sin_filtro` | devuelve de todos los libros |
| `test_obtener_fragmento_por_id` | busca por campo `id`, no por `_id` |
| `test_version_inicial` | `obtener_version()` devuelve `0` |
| `test_incrementar_version` | tres incrementos → `obtener_version()` devuelve `3` |
| `test_guardar_fragmentos_upsert` | guardar dos veces el mismo fragmento no duplica |

---

## Fase 4 — `db.py` (singleton de conexión)

**Archivo a crear:** `db.py`

**Qué expone:**

```python
def get_db_async() -> AsyncDatabase   # para FastAPI
def get_db_sync()  -> Database        # para server.py (proceso MCP)
```

**Comportamiento:**
- Lee `MONGODB_URL` y `MONGODB_DB` del entorno (vía `config.py`).
- Crea el cliente **una sola vez** por proceso (patrón singleton).
- No hace ping aquí (el ping lo hace el lifespan de FastAPI).

**Sin tests propios** (se testa en integración con MongoBookRepository).

---

## Fase 5 — `MongoBookRepository`

**Archivo a crear:** `repositories/mongo.py`

**Qué hace al inicializarse:**
- Recibe la `AsyncDatabase` como argumento del constructor.
- Crea índices (si no existen) vía `create_index`.

**Creación de índices (en método `async def inicializar()`):**

```
libros.slug         → único
libros.estado       → no único
fragmentos.id       → único
fragmentos.libro_slug
fragmentos.tags
fragmentos.(libro_slug, orden)  → compuesto
```

**Integración con lifespan de FastAPI (en `main.py`):**

```python
repo = MongoBookRepository(await get_db_async())
await repo.inicializar()
```

**Sin tests unitarios propios en esta spec** (los tests del protocolo los
cubre `FakeBookRepository`; los de integración con Mongo real son
opcionales y van en `tests/test_integracion_mongo.py` marcados con
`@pytest.mark.integration`).

---

## Fase 6 — `seed_from_json.py`

**Archivo a crear:** `seed_from_json.py` (en la raíz del proyecto)

**Flujo:**

```
1. Cargar .env (python-dotenv)
2. Conectar con MongoClient síncrono
3. upsert meta {"_id": "corpus", "version": 0}
4. Leer fundacion.json
5. upsert libro raíz (por slug "fundacion-las-varillas")
6. Para cada documento JSON:
   a. Construir FragmentoDB con id = f"fundacion_{i:02d}"
   b. normalizar_tags()
   c. upsert por campo "id"
7. Imprimir resumen
```

**Criterio de idempotencia:** Ejecutar el script N veces sobre la misma DB
produce exactamente el mismo estado que ejecutarlo 1 vez.

---

## Fase 7 — `config.py` actualizado

**Archivo a modificar:** `config.py`

**Variables nuevas:**

| Variable | Tipo | Default | Fuente |
|---|---|---|---|
| `MONGODB_URL` | `str` | `"mongodb://localhost:27017"` | `.env` |
| `MONGODB_DB` | `str` | `"lasvarillas"` | `.env` |
| `ADMIN_KEY` | `str` | `""` | `.env` (obligatorio en producción) |
| `CORS_ORIGINS` | `list[str]` | `["http://localhost:5173", "http://localhost:5174"]` | `.env` |

**Variables a conservar:** `OLLAMA_URL`, `MODELO`, `HOST`, `PORT`, `MAX_ITER`, `MAX_MSG_CHARS`, `MAX_HISTORY`.

**Variables a eliminar:** `DATA_FILE` (ya no se usa `fundacion.json` en config).

**Implementación:** Usar `pydantic-settings` con `BaseSettings` y `SettingsConfigDict(env_file=".env")`.

---

## Fase 8 — `requirements.txt` actualizado

**Archivo a modificar:** `requirements.txt`

**Agregar:**
```
pymongo>=4.9
pytest>=8.0
pytest-asyncio>=0.24
```

**Conservar:** `mcp>=1.2,<2`, `requests`, `fastapi`, `uvicorn[standard]`, `pydantic>=2`, `pydantic-settings`, `python-dotenv`.

**Eliminar:** Nada (no había `motor` ni `pytest` previos).

---

## Orden de ejecución de tasks

Ver `tasks.md` para el desglose exacto. El orden de implementación es:

```
T1 → T2 → T3 → T4 → T5 → T6 → T7 → T8
```

Ninguna task puede marcarse como HECHA hasta que sus tests pasen en verde.
