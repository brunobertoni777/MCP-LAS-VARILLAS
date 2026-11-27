# CLAUDE.md — Constitución del Proyecto
# Taller MCP 3: Biblioteca Multi-libro · Las Varillas Digital

## Idioma

Todo el código, comentarios, docstrings, nombres de variables de dominio,
mensajes de error y tests se escriben en **español**, salvo palabras técnicas
sin traducción consolidada (`slug`, `hash`, `endpoint`, `backoffice`, `seed`).

---

## Descripción del sistema

Plataforma de biblioteca histórica digital con:

- **Backend** FastAPI (Python 3.13) + MongoDB (via `pymongo` con `AsyncMongoClient`).
- **Servidor MCP** (`server.py`) corriendo como subproceso separado vía `stdio`.
  Usa `pymongo` síncrono (`MongoClient`) porque `FastMCP` no es async.
- **App Usuario** React + Vite en puerto **5173**.
- **Backoffice** React + Vite en puerto **5174**.
- **LLM local** vía Ollama.

---

## Variables de entorno (`.env` — NUNCA en el repo)

| Variable | Ejemplo | Descripción |
|---|---|---|
| `MONGODB_URL` | `mongodb://localhost:27017` | URI de conexión a MongoDB |
| `MONGODB_DB` | `lasvarillas` | Nombre de la base de datos |
| `ADMIN_KEY` | `cambiame` | Clave para los endpoints `/api/admin/...` |
| `CORS_ORIGINS` | `http://localhost:5173,http://localhost:5174` | Orígenes permitidos para CORS (separados por coma) |
| `OLLAMA_URL` | `http://localhost:11434/api/chat` | URL de Ollama |
| `OLLAMA_MODEL` | `llama3.2` | Modelo a usar |
| `HOST` | `127.0.0.1` | Host del backend |
| `PORT` | `8000` | Puerto del backend |

> **Regla:** `.env` está en `.gitignore`. Copiar `.env.example` y completar.
> Nunca imprimir ni loguear el valor de `ADMIN_KEY` ni de `MONGODB_URL`.

---

## Comandos esenciales

### Backend

```bash
# Instalar dependencias
pip install -r requirements.txt

# Variables de entorno
cp .env.example .env
# (editar .env con los valores reales)

# Iniciar backend (modo desarrollo)
uvicorn main:app --reload --host 127.0.0.1 --port 8000

# Tests unitarios (SIN red, SIN Mongo real — usan FakeBookRepository)
pytest tests/ -v

# Tests de una capa específica
pytest tests/test_modelos.py -v
pytest tests/test_repositorio_fake.py -v
pytest tests/test_fragmentador.py -v
pytest tests/test_agente.py -v

# Seed inicial (migra fundacion.json a MongoDB, idempotente)
python seed_from_json.py
```

### Frontend (App Usuario — puerto 5173)

```bash
cd frontend
npm install
npm run dev
npm run build
```

### Backoffice (puerto 5174)

```bash
cd backoffice
npm install
npm run dev
npm run build
```

### MongoDB local (desarrollo)

```bash
# Con Docker (recomendado)
docker run -d --name mongo-lv -p 27017:27017 mongo:7

# O usar instalación local de MongoDB
```

---

## Mapa de capas

```
PROYECTO_MCP_LV-main/
│
├── CLAUDE.md                  ← este archivo (constitución)
├── .env.example               ← plantilla de variables (sin secretos)
├── .gitignore
├── requirements.txt
│
├── config.py                  ← Configuración vía pydantic-settings + .env
├── db.py                      ← Cliente MongoDB singleton (get_db_async / get_db_sync)
│
├── models/
│   ├── libro.py               ← Pydantic v2: LibroIn, LibroOut, LibroDB
│   └── fragmento.py           ← Pydantic v2: FragmentoIn, FragmentoOut, FragmentoDB
│
├── repositories/
│   ├── base.py                ← Protocolo abstracto BookRepository
│   ├── fake.py                ← FakeBookRepository (en memoria, para tests)
│   └── mongo.py               ← MongoBookRepository (AsyncMongoClient)
│
├── services/
│   ├── fragmentador.py        ← Lógica pura de partición 800-1500 chars
│   └── tagger.py              ← Protocolo enchufable Tagger
│
├── routers/
│   ├── publico.py             ← GET /api/libros, GET /api/libros/{slug}
│   └── admin.py               ← Todos los /api/admin/... (requiere X-Admin-Key)
│
├── auth.py                    ← Dependencia FastAPI: valida X-Admin-Key
├── agent.py                   ← Loop agentico (sin cambios estructurales)
├── llm.py                     ← Protocolo LLMClient + OllamaClient
├── mcp_client.py              ← MCPManager (gestiona subproceso server.py)
├── main.py                    ← FastAPI app: lifespan, monta routers, WS /ws/chat
│
├── server.py                  ← Proceso MCP (stdio): 4 tools multi-libro
│                                 Usa MongoClient síncrono
│
├── seed_from_json.py          ← Script de migración idempotente desde fundacion.json
│
├── tests/
│   ├── test_modelos.py
│   ├── test_repositorio_fake.py
│   ├── test_fragmentador.py
│   └── test_agente.py
│
├── specs/                     ← Especificaciones SDD (nunca borrar)
│   └── 01-mongodb/
│       ├── spec.md
│       ├── plan.md
│       └── tasks.md
│
├── docs/
│   └── prompts.md             ← Registro de prompts de cada sesión
│
├── frontend/                  ← React + Vite, puerto 5173
├── backoffice/                ← React + Vite, puerto 5174
│
├── fundacion.json             ← Datos originales (solo para seed, no eliminar)
├── assets/                    ← SVGs decorativos
└── index.html                 ← Frontend legacy (reemplazado por React)
```

---

## Reglas estrictas

### Seguridad

- **Ningún secreto en el repositorio.** `ADMIN_KEY` y `MONGODB_URL` van
  exclusivamente en `.env` (que está en `.gitignore`).
- `.env.example` documenta las variables con valores de ejemplo, **nunca** reales.
- Nunca loguear ni imprimir los valores de `ADMIN_KEY` o `MONGODB_URL`.
  Si hay que validar la conexión al arrancar, loguear solo `✓ MongoDB conectado`
  o `✗ MongoDB no disponible` sin exponer la URI.

### Tests

- Los tests unitarios **nunca** abren conexiones de red ni se conectan a MongoDB.
- Toda lógica de negocio recibe el repositorio por **inyección de dependencia**.
- Usar `FakeBookRepository` en todos los tests.
- Un test que tarda más de **2 segundos** es sospechoso; reportarlo.
- Correr `pytest tests/ -v` debe terminar en verde antes de cada commit.

### Driver de MongoDB

- **FastAPI** (async): `pymongo.AsyncMongoClient` — no instalar `motor`.
- **server.py** (MCP, proceso síncrono): `pymongo.MongoClient` síncrono.
- Una sola dependencia en `requirements.txt`: `pymongo>=4.9`.

### Contrato de nombres (literal, no negociable)

Los nombres de colecciones, campos, herramientas MCP y endpoints son los
especificados en `specs/`. No se aceptan sinónimos ni traducciones.

| Nombre canónico | Prohibido |
|---|---|
| `libros` (colección Mongo) | `books`, `documentos`, `fundacion` |
| `fragmentos` (colección Mongo) | `chunks`, `partes`, `secciones` |
| `meta` (colección Mongo) | `metadata`, `config`, `versiones` |
| `slug` (campo) | `id_texto`, `nombre_clave`, `key` |
| `fuente_tipo` (campo) | `tipo`, `source_type`, `kind` |
| `estado` (campo) | `status`, `publicado` (como bool) |
| `listar_libros` (tool MCP) | `listar_indice`, `get_books` |
| `buscar_en_biblioteca` (tool MCP) | `buscar_fundacion`, `search` |
| `leer_fragmento` (tool MCP) | `get_fragmento`, `read_chunk` |
| `relacionados` (tool MCP) | `related`, `similares` |
| `BookRepository` (clase base) | `Repositorio`, `BaseRepo` |
| `FakeBookRepository` (fake) | `MockRepo`, `InMemoryRepo` |
| `MongoBookRepository` (impl) | `MongoRepo`, `DatabaseRepo` |

### Fragmentación

- Los bloques tienen entre **800 y 1500 caracteres** (contando solo texto, no Markdown).
- Nunca se corta en medio de una frase (el corte ocurre en `.`, `?`, `!` o `\n\n`).
- Los títulos Markdown (`#`, `##`, `###`) siempre inician un nuevo fragmento.
- La lógica vive en `services/fragmentador.py` y es **pura** (sin I/O, sin red).

### Normalización de tags

Al **guardar** un fragmento en MongoDB, los tags deben:
1. Convertirse a minúsculas.
2. Quitarles tildes y diacríticos (NFD → filtrar categoría Mn).
3. Eliminar duplicados.
4. Ordenarse alfabéticamente.

La función `normalizar_tags(tags: list[str]) -> list[str]` vive en
`services/tagger.py` y es importable por cualquier capa.

### Flujo de publicación

1. `POST /api/admin/libros` → crea libro con `estado: "borrador"`, devuelve `carga_id`.
2. `PUT /api/admin/cargas/{carga_id}/partes/{n}` → recibe parte de texto (idempotente).
3. `GET /api/admin/cargas/{carga_id}` → informa partes ya recibidas (para reanudación).
4. `POST /api/admin/cargas/{carga_id}/finalizar` → verifica SHA-256, ensambla, fragmenta.
5. `POST /api/admin/libros/{slug}/publicar` → `estado: "publicado"` + incrementa `meta.version`.
6. El servidor MCP detecta el nuevo `meta.version` en su próximo ciclo y recarga catálogo.

---

## Metodología SDD aplicada a este proyecto

Cada parte sigue el ciclo:

```
spec.md  →  plan.md  →  tasks.md  →  código  →  tests en verde
```

**Nunca se escribe código de aplicación sin `spec.md` aprobada.**

Las specs viven en `specs/<NN>-<nombre>/` y **nunca se borran** una vez aprobadas.

---

## Preguntas abiertas (a responder antes de cada spec)

*(Se tachará cada una al resolverse en `docs/prompts.md`)*

- [ ] ¿MongoDB Atlas o local? (impacta TLS en la URI)
- [ ] ¿El Tagger es un módulo interno o una API externa?
- [ ] ¿Los 5 docs de `fundacion.json` se migran como el primer libro o se descartan?
- [ ] ¿Hay límite máximo de partes por carga o de tamaño total de libro?
- [ ] ¿Se necesita búsqueda vectorial o solo por tags/texto?

---

## Decisiones no obvias (Parte 03 — spec `03-endpoints-backend`)

**Contrato de referencia:** sección **17.2 del PDF del taller**. Esa tabla no
está en el repo; las rutas se compararon contra ella y contra
`specs/03-endpoints-backend/spec.md` ("Contratos HTTP"; "Decisiones de
contrato"). Evidencia en `specs/03-endpoints-backend/verificacion.md`.

### Rutas reales

- `GET /api/admin/libros`, `GET /api/admin/libros/{slug}` (admin, `X-Admin-Key`;
  incluye borradores y `hash_texto`; `id` no `_id`).
- `POST /api/admin/libros/{slug}/publicar`, `POST /api/admin/libros/{slug}/despublicar`
  → `TransicionLibroOut`; `404` inexistente, `409` sin fragmentos / transición
  inválida sin efectos; `meta.version` +1 solo en transición real.
- `DELETE /api/admin/libros/{slug}` → `EliminarLibroOut`; borra libro + todos
  sus fragmentos; `meta.version` +1 solo si estaba `publicado`; `404`.
- `GET /api/libros`, `GET /api/libros/{slug}` (**público**, sin auth; solo
  `publicado`; `LibroOut` sin `hash_texto`; `creado` desc + `slug` asc; `404`
  genérico `"Libro no encontrado."`, no filtra borradores). Router público en
  `routers/publico.py`, montado en `main.py`, comparte `get_repo`.
- Parte 02 sin cambios: `POST /api/admin/libros`, `PUT
  /api/admin/cargas/{carga_id}/partes/{n}`, `GET /api/admin/cargas/{carga_id}`,
  `POST /api/admin/cargas/{carga_id}/finalizar`.

### Única divergencia vs. contrato 17.2 / spec

- **`PATCH /api/admin/fragmentos/{fragmento_id}` es un PATCH plano, no anidado
  bajo `/api/admin/libros/{slug}/...`, y el parámetro se llama `fragmento_id`
  (no `id`).** Decisión **consciente** (spec 03, "Decisiones propuestas a
  confirmar" #1; contrato 3; verificación). El `id` del fragmento es único
  global y ya contiene el slug. Todo lo demás sigue el contrato.

### `meta.version` (ya para el futuro `server.py` MCP)

- empieza en `0`, nunca decrece; `+1` por cada operación exitosa que afecte el
  catálogo público: publicar, despublicar, PATCH real de fragmento en libro
  publicado, DELETE de libro publicado. No-op, rechazos (`404`/`409`/`422`) y
  operaciones sobre borradores no incrementan. `obtener_version()` /
  `incrementar_version()`; Mongo `$inc` atómico en `meta` (`_id="corpus"`);
  sin transacciones multi-colección. **No se toca `server.py`.**

### `normalizar_tags()` (criterio A2) vs. regla 4

- **`normalizar_tags()` (`services/tagger.py`) NO ordena alfabéticamente:**
  minúsculas + sin diacríticos (NFD, filtrar `Mn`) + sin duplicados + **orden
  de primera aparición**. Es el **criterio A2**.
- La **regla 4** de este archivo (`CLAUDE.md`, "Normalización de tags", punto
  4) dice "Ordenarse alfabéticamente": **es incorrecta / está en conflicto.**
  **Lo correcto es corregir la regla 4 de `CLAUDE.md`, NO el código**; el
  código y los tests están alineados con A2. (Cambiar `normalizar_tags()`
  para ordenar rompería tests y A2.) Ver nota en
  `specs/03-endpoints-backend/tasks.md` (T3) y `verificacion.md`.

### Persistencia

- `LibroOut.id` valida con alias `_id` pero **serializa `id`**
  (`serialization_alias="id"`); `LibroAdminOut` agrega `hash_texto`.
- `MongoBookRepository` normaliza `_id` (`ObjectId`) a `str` antes de validar
  `LibroDB` (`_documento_a_libro`); `listar_libros_publicados()` delega en
  `listar_libros("publicado")`; orden `creado` desc + `slug` asc;
  `actualizar_fragmento()` normaliza tags/`tagueo`, `True` solo si cambió real.
- `PATCH` `tagueo`: merge parcial `exclude_unset=True`; si se envían `tags`,
  `tagueo.origen = "manual"`. `meta.version` no se incrementa en el repositorio.

### Verificación

- `specs/03-endpoints-backend/verificacion.md`: C1–C15, evidencia
  `archivo:línea`, `Cumple (lógica, con fake)`, **`Sin verificar`** todo lo que
  dependa de **Mongo real** (publicar/borrar + `meta.version`, índices) con
  pasos manuales. Suite `python -m pytest -q` verde; `npm --prefix frontend
  test` verde; sin secretos; sin dependencias nuevas; sin tocar `server.py` ni
  `/ws/chat`.
