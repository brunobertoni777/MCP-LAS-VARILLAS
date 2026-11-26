# tasks.md — Parte 01: Base de Datos MongoDB
# Taller MCP 3 · Las Varillas Digital

**Derivado de:** `specs/01-mongodb/plan.md`  
**Estado:** PENDIENTE  

> Convención de estado: `[ ]` pendiente · `[~]` en curso · `[x]` hecho · `[!]` bloqueado

---

## T1 — `requirements.txt` y entorno base

**Estado:** `[x]`  
**Fase plan:** Fase 8  
**Tiempo estimado:** 5 min

### Qué hacer

Actualizar `requirements.txt` agregando:

```
pymongo>=4.9
pytest>=8.0
pytest-asyncio>=0.24
```

Verificar con:

```bash
pip install -r requirements.txt
python -c "import pymongo; print(pymongo.version)"
python -c "import pytest; print(pytest.__version__)"
```

### Criterio de aceptación

- `pip install -r requirements.txt` termina sin errores.
- `python -c "import pymongo"` no lanza excepciones.

### Notas

- No agregar `motor`. El driver único es `pymongo>=4.9`.
- `pytest-asyncio` es necesario para tests de métodos `async def` en `FakeBookRepository`.

---

## T2 — `config.py` con `pydantic-settings`

**Estado:** `[ ]`  
**Fase plan:** Fase 7  
**Dependencias:** T1  
**Tiempo estimado:** 15 min

### Qué hacer

Reescribir `config.py` usando `pydantic-settings`:

- Clase `Settings(BaseSettings)` con `SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")`.
- Instancia singleton `settings = Settings()`.
- El resto del código importa `from config import settings`.

### Variables a incluir

| Variable | Tipo | Default |
|---|---|---|
| `MONGODB_URL` | `str` | `"mongodb://localhost:27017"` |
| `MONGODB_DB` | `str` | `"lasvarillas"` |
| `ADMIN_KEY` | `str` | `""` |
| `CORS_ORIGINS` | `list[str]` | `["http://localhost:5173", "http://localhost:5174"]` |
| `OLLAMA_URL` | `str` | `"http://localhost:11434/api/chat"` |
| `OLLAMA_MODEL` | `str` | `"llama3.2"` |
| `HOST` | `str` | `"127.0.0.1"` |
| `PORT` | `int` | `8000` |
| `MAX_ITER` | `int` | `5` |
| `MAX_MSG_CHARS` | `int` | `2000` |
| `MAX_HISTORY` | `int` | `20` |

**Variables eliminadas:** `DATA_FILE`, `INDEX_FILE`, `ASSETS_DIR` pasan a ser
constantes locales en `main.py` o se calculan con `Path(__file__).parent`.

### Criterio de aceptación

- `python -c "from config import settings; print(settings.MONGODB_DB)"` imprime `lasvarillas`.
- Si `.env` tiene `MONGODB_DB=test`, lo sobreescribe correctamente.
- Nunca se imprime `ADMIN_KEY` en ningún log.

### Archivo a crear también

`.env.example` con:

```dotenv
MONGODB_URL=mongodb://localhost:27017
MONGODB_DB=lasvarillas
ADMIN_KEY=cambiame
CORS_ORIGINS=http://localhost:5173,http://localhost:5174
OLLAMA_URL=http://localhost:11434/api/chat
OLLAMA_MODEL=llama3.2
HOST=127.0.0.1
PORT=8000
```

---

## T3 — Modelos Pydantic (`models/`)

**Estado:** `[ ]`  
**Fase plan:** Fase 1  
**Dependencias:** T2  
**Tiempo estimado:** 25 min

### Qué hacer

Crear el paquete `models/` con `__init__.py` vacío y:

**`models/libro.py`:**
- `LibroIn` — validación de entrada (slug opcional, titulo, autor, anio, fuente_tipo, resumen, temas).
- `LibroOut` — salida pública (excluye `hash_texto`; `_id` serializado como `id: str`).
- `LibroDB` — representación interna (todos los campos, `creado` con default UTC).

**`models/fragmento.py`:**
- `TagueoInfo` — `origen: Literal["automatico", "manual"]`, `revisado: bool = False`.
- `FragmentoIn` — todos los campos opcionales (para PATCH parcial).
- `FragmentoOut` — salida pública (excluye `_id`, `libro_id`).
- `FragmentoDB` — representación interna completa.

### Restricciones de validación

- `slug`: regex `^[a-z0-9][a-z0-9-]*[a-z0-9]$` (mínimo 2 chars). Si no se provee en `LibroIn`, se genera en el router.
- `anio`: `ge=1800, le=2100`.
- `contenido` en `FragmentoDB`: `min_length=1`.
- `orden`: `ge=1`.

### Criterio de aceptación

Todos los tests de `tests/test_modelos.py` (sección modelos) en verde:

```
test_libro_in_slug_invalido         PASSED
test_libro_in_anio_fuera_de_rango   PASSED
test_libro_db_roundtrip             PASSED
test_tagueo_info_default            PASSED
test_fragmento_id_formato           PASSED
```

---

## T4 — `normalizar_tags()` en `services/tagger.py`

**Estado:** `[ ]`  
**Fase plan:** Fase 2  
**Dependencias:** T3  
**Tiempo estimado:** 20 min

### Qué hacer

Crear `services/` con `__init__.py` vacío y `services/tagger.py` con:

```python
def normalizar_tags(tags: list[str]) -> list[str]:
    ...
```

Pasos internos (en orden):
1. `.strip()` a cada tag.
2. `.lower()`.
3. `unicodedata.normalize("NFD", s)` → filtrar chars con categoría `"Mn"`.
4. Eliminar strings vacíos resultantes.
5. Eliminar duplicados (preservar primera aparición antes de ordenar).
6. Ordenar alfabéticamente.

### Criterio de aceptación

Todos los tests de `tests/test_modelos.py` (sección tags) en verde:

```
test_normalizar_tags_tildes            PASSED
test_normalizar_tags_mayusculas        PASSED
test_normalizar_tags_duplicados        PASSED
test_normalizar_tags_vacios            PASSED
test_normalizar_tags_lista_vacia       PASSED
test_normalizar_tags_enye              PASSED
```

**Tabla de casos de prueba exactos:**

| Input | Output esperado |
|---|---|
| `["Rubén Arce", "1903", "rubén arce"]` | `["1903", "ruben arce"]` |
| `["Las Varillas", "las varillas"]` | `["las varillas"]` |
| `["", "   "]` | `[]` |
| `[]` | `[]` |
| `["Ñoño", "nono"]` | `["nono"]` |
| `["Córdoba", "cordoba", "CORDOBA"]` | `["cordoba"]` |

---

## T5 — `BookRepository` (protocolo) + `FakeBookRepository`

**Estado:** `[x]`  
**Fase plan:** Fase 3  
**Dependencias:** T4  
**Tiempo estimado:** 40 min

### Qué hacer

**`repositories/base.py`:**  
Definir `BookRepository` como `typing.Protocol` con todos los métodos
especificados en `spec.md` sección A1. Todos los métodos son `async def`.

**`repositories/fake.py`:**  
Implementar `FakeBookRepository` satisfaciendo el protocolo.
Constructor:
```python
def __init__(self, libros=None, fragmentos=None, version=0): ...
```

### Criterio de aceptación

Todos los tests de `tests/test_repositorio_fake.py` en verde (11 tests):

```
test_crear_y_listar_libro              PASSED
test_publicar_libro                    PASSED
test_obtener_libro_inexistente         PASSED
test_eliminar_libro_elimina_fragmentos PASSED
test_guardar_fragmentos_normaliza_tags PASSED
test_buscar_por_tags_filtra_por_libro  PASSED
test_buscar_por_tags_sin_filtro        PASSED
test_obtener_fragmento_por_id          PASSED
test_version_inicial                   PASSED
test_incrementar_version               PASSED
test_guardar_fragmentos_upsert         PASSED
```

### Notas

- `pytest-asyncio` debe estar configurado con `asyncio_mode = "auto"` en `pytest.ini` o `pyproject.toml`.
- Los tests no abren ninguna conexión de red.

---

## T6 — `db.py` (singleton de conexión)

**Estado:** `[x]`  
**Fase plan:** Fase 4  
**Dependencias:** T2  
**Tiempo estimado:** 15 min

### Qué hacer

Crear `db.py` con:

```python
def get_db_async() -> pymongo.asynchronous.database.AsyncDatabase
def get_db_sync()  -> pymongo.synchronous.database.Database
```

Ambas funciones leen `settings.MONGODB_URL` y `settings.MONGODB_DB`.
El cliente se crea una sola vez (singleton a nivel módulo, en variable privada).

### Criterio de aceptación

- `python -c "from db import get_db_sync; db = get_db_sync(); print(db.name)"` imprime el nombre de la DB (con MongoDB corriendo).
- Si MongoDB no está disponible, el import no falla — solo falla al hacer la primera operación.

---

## T7 — `MongoBookRepository` + índices

**Estado:** `[x]`  
**Fase plan:** Fase 5  
**Dependencias:** T5, T6  
**Tiempo estimado:** 45 min

### Qué hacer

Crear `repositories/mongo.py` con `MongoBookRepository`:

- Constructor: `def __init__(self, db: AsyncDatabase)`.
- Método `async def inicializar()` que crea todos los índices con `create_index`.
- Implementación de todos los métodos del protocolo `BookRepository`.

### Implementación de métodos clave

**`guardar_fragmentos`:**
1. Llama `normalizar_tags()` a cada fragmento antes de insertar.
2. Usa `replace_one({"id": f.id}, f.model_dump(exclude={"_id"}), upsert=True)` para cada fragmento.

**`eliminar_libro`:**
1. Llama `eliminar_fragmentos(slug)` primero.
2. Luego `delete_one({"slug": slug})` en `libros`.

**`buscar_por_tags`:**
- Query: `{"tags": {"$in": tags_normalizados}}` + opcional `{"libro_slug": libro_slug}`.

**`incrementar_version`:**
- `find_one_and_update({"_id": "corpus"}, {"$inc": {"version": 1}}, upsert=True, return_document=ReturnDocument.AFTER)`.

### Criterio de aceptación

- Con MongoDB corriendo: `python -c "import asyncio; from db import get_db_async; from repositories.mongo import MongoBookRepository; asyncio.run(MongoBookRepository(asyncio.run(get_db_async())).inicializar()); print('OK')"` no lanza errores.
- Los índices aparecen en `db.libros.index_information()`.
- Tests de integración opcionales marcados `@pytest.mark.integration` pasan si Mongo está disponible.

---

## T8 — `seed_from_json.py`

**Estado:** `[x]`  
**Fase plan:** Fase 6  
**Dependencias:** T7  
**Tiempo estimado:** 30 min

### Qué hacer

Crear `seed_from_json.py` en la raíz del proyecto siguiendo el flujo
exacto descrito en `spec.md` sección A-seed.

### Criterio de aceptación

```bash
# Primera ejecución (DB vacía):
python seed_from_json.py
# → "Libros insertados: 1, fragmentos insertados: 5"

# Segunda ejecución (misma DB):
python seed_from_json.py
# → "ya existe, omitiendo (fundacion-las-varillas)"
# → "Libros insertados: 0, fragmentos insertados: 0"

# En ambos casos, el estado de la DB es idéntico.
```

Verificar manualmente:
- Colección `libros`: 1 documento con `slug: "fundacion-las-varillas"`.
- Colección `fragmentos`: 5 documentos con ids `fundacion_01` a `fundacion_05`.
- Colección `meta`: 1 documento `{"_id": "corpus", "version": 0}`.
- Todos los tags están normalizados (sin mayúsculas ni tildes).

---

## Checklist de cierre de la Parte 01

Antes de declarar la Parte 01 como COMPLETA y avanzar a `specs/02-endpoints/`:

- [x] T1 — requirements.txt actualizado e instalado
- [x] T2 — config.py reescrito + .env.example creado
- [x] T3 — modelos Pydantic con tests en verde
- [x] T4 — normalizar_tags() con tests en verde
- [x] T5 — BookRepository + FakeBookRepository con 11 tests en verde
- [x] T6 — db.py funcionando
- [x] T7 — MongoBookRepository con índices
- [x] T8 — seed_from_json.py idempotente verificado manualmente
- [x] `pytest tests/ -v` → 0 fallos, 0 errores (excluye `@pytest.mark.integration`)
- [x] Revisión de que ningún archivo nuevo contiene `ADMIN_KEY` ni `MONGODB_URL` en texto plano
