# Tareas 02 — Carga por partes e Ingesta
# Taller MCP 3 · Las Varillas Digital

**Derivado de:** `specs/02-carga-por-partes/plan.md`  
**Estado:** PENDIENTE  

> Convención de estado: `[ ]` pendiente · `[~]` en curso · `[x]` hecho · `[!]` bloqueado

---

## T1 — Autenticación en rutas admin (`auth.py`)

**Estado:** `[x]`  
- **Cubre:** B8
- **Qué hacer:** Crear dependencia FastAPI `validar_admin_key` que extrae el header `X-Admin-Key` y lo compara con `settings.ADMIN_KEY.get_secret_value()`. Si falta o es incorrecto, lanza `HTTPException(status_code=401, detail="Clave de administración inválida o ausente")`.
- **Se comprueba con:** `tests/test_auth.py` (petición sin header -> 401, con header inválido -> 401, con header correcto -> 200).

---

## T2 — Fragmentador semántico puro (`services/fragmentador.py`)

**Estado:** `[x]`  
- **Cubre:** B6
- **Qué hacer:** Implementar la función pura `fragmentar_texto(texto: str, libro_slug: str, min_chars: int = 800, max_chars: int = 1500) -> list[FragmentoDB]`:
  - Detectar títulos Markdown (`#` o `##`) para abrir nuevas secciones.
  - Agrupar párrafos en bloques de ~800 a 1500 caracteres sin cortar jamás una oración por la mitad.
  - Unir fragmentos residuales (< 300 caracteres) con el bloque contiguo.
  - Asignar `id: f"{libro_slug}_{orden:02d}"` y `orden` incremental correlativo.
- **Se comprueba con:** `tests/test_fragmentador.py` (verificando longitud de fragmentos, conservación íntegra del texto y respeto de encabezados).

---

## T3 — Protocolo `Tagger` enchufable y `ManualTagger` (`services/tagger.py`)

**Estado:** `[x]`  
- **Cubre:** B7
- **Qué hacer:**
  - Definir el protocolo formal `Tagger` con método `async def sugerir(self, fragmento: FragmentoDB, libro: LibroDB) -> dict`.
  - Implementar `ManualTagger` (devuelve `{}` o tags vacíos sin bloquear).
  - Wrapper de ejecución segura `ejecutar_tagueo_seguro(tagger, fragmentos, libro)` que capture cualquier excepción del tagger sin abortar la carga.
- **Se comprueba con:** `tests/test_tagger.py` (simular tagger lento o que lanza excepción, confirmando que los fragmentos quedan con `tagueo.revisado = False` y la carga continúa).

---

## T4 — Modelos Pydantic para Cargas (`models/carga.py`)

**Estado:** `[x]`  
- **Cubre:** B2, B3, B4, B5
- **Qué hacer:** Crear modelos de validación para las peticiones admin:
  - `ParteCargaIn`: `total: int`, `texto: str` (con validador de longitud máxima).
  - `EstadoCargaOut`: `carga_id: str`, `total_partes: int`, `partes_recibidas: list[int]`.
  - `FinalizarCargaIn`: `hash_sha256: str`.
- **Se comprueba con:** Tests en `tests/test_modelos_carga.py`.

---

## T5 — Endpoints de Carga de Partes y Reanudación (`routers/admin.py`)

**Estado:** `[x]`  
- **Cubre:** B2, B3, B5, B8
- **Qué hacer:**
  - `POST /api/admin/libros`: crea libro en borrador y devuelve `carga_id`.
  - `PUT /api/admin/cargas/{carga_id}/partes/{n}`: almacena la parte `{total, texto}` de forma idempotente. Si el texto supera el tope máximo del servidor (ej: 150.000 chars), responder `413 Payload Too Large`.
  - `GET /api/admin/cargas/{carga_id}`: lista qué números de parte ya se han recibido.
- **Se comprueba con:** `tests/test_admin_cargas.py` (reenvío de misma parte sin duplicar, verificación de partes recibidas para reanudar, reanudación completa de 4 partes con finalización SHA-256, y respuesta 413 ante partes gigantes).

---

## T6 — Endpoint de Finalización, Hash SHA-256 e Ingesta (`routers/admin.py`)

**Estado:** `[x]`  
- **Cubre:** B4, B7
- **Qué hacer:**
  - `POST /api/admin/cargas/{carga_id}/finalizar`:
    1. Verifica que se hayan recibido todas las partes (de 1 a `total`).
    2. Concatena el texto en orden exacto.
    3. Calcula `hashlib.sha256(texto.encode('utf-8')).hexdigest()`.
    4. Compara con `hash_sha256` recibido. Si no coincide, retorna 400.
    5. Verifica que ningún libro existente tenga ese mismo `hash_texto` (aviso 409 o advertencia).
    6. Ejecuta `fragmentar_texto` y persiste los fragmentos en `BookRepository`.
    7. Actualiza el libro con su `hash_texto`.
- **Se comprueba con:** `tests/test_admin_cargas.py` (caso exitoso, caso hash discrepante, caso partes faltantes).

---

## T7 — Especificación y Pruebas de `dividirTexto` para Frontend

**Estado:** `[x]`  
- **Cubre:** B1
- **Qué hacer:** Documentar y probar la lógica pura de corte en cliente `dividirTexto(texto, limite)`.
- **Se comprueba con:** `tests/test_divisor.py` (pytest) y `frontend/src/utils/dividirTexto.test.js` (`npm --prefix frontend test` con `node --test`, 7/7 en verde para 350.000 chars, límites `#`/`\n\n`, acentos y sin corte de oraciones).

---

## Checklist de cierre de la Parte 02

- [x] T1 — Autenticación en rutas admin (`auth.py`) con 401/403.
- [x] T2 — Fragmentador semántico puro (800–1500 chars) respetando títulos `#`.
- [x] T3 — Protocolo `Tagger` enchufable y resiliente a errores.
- [x] T4 — Modelos Pydantic de transporte de cargas.
- [x] T5 — Endpoints de subida idempotente de partes y reanudación con tope 413.
- [x] T6 — Ensamblado, verificación SHA-256 e ingesta completa de fragmentos.
- [x] T7 — Lógica cliente `dividirTexto` verificada (Python + JS `node --test`).
- [x] Fix de `_sanitizar_mensaje` verificado con 5 tests en `tests/test_main_admin.py` (contraseña vacía, `%40`, caracteres especiales, simple y URL completa).
- [x] `pytest tests/ -v` pasando en verde (136/136).
- [x] Informe de verificación `specs/02-carga-por-partes/verificacion.md` completado.

**Nota de proceso (B8/main.py):** El paso rojo no se pudo ejecutar con `main.py` antiguo porque importaba constantes del Taller 2.2 (`SERVER_SCRIPT`, `ALLOWED_ORIGINS`, `MODELO`) que ya no existían en `config.py`. Se pasó directamente a implementación. Se agregaron aliases de compatibilidad a `config.py` (`MAX_ITER`, `MAX_HISTORY`, `TOOL_STATUS`) para que `agent.py` del Taller 2.2 siga funcionando sin modificación. El test demostró un bug real de seguridad (la excepción original exponía la contraseña); se corrigió con `_sanitizar_mensaje()` en `main.py` y se verificó con `caplog`.

**Nota de proceso (A5/`_sanitizar_mensaje`):** Al retomar la sesión, el fix ya estaba implementado en `main.py:45-78` y los 5 tests de `TestSanitizarMensaje` ya existían en `tests/test_main_admin.py:168-218`; se verificaron en verde sin duplicarlos. El total de la suite quedó en 136/136.
