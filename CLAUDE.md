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
