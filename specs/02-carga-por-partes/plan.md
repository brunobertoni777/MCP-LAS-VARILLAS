# Plan 02 — Carga por partes e Ingesta
# Taller MCP 3 · Las Varillas Digital

**Derivado de:** `specs/02-carga-por-partes/spec.md`  
**Estado:** BORRADOR — para revisión y clarificación  

---

## Enfoque de Arquitectura

El backend no debe recibir archivos gigantes de una sola vez para prevenir desbordes de memoria y cortes por timeout. El frontend se encarga de trocear el archivo en fragmentos de transporte (~100.000 caracteres) respetando cortes naturales de párrafos o títulos. El servidor guarda las partes en una colección temporal `cargas`, lo que permite idempotencia por número de parte y reanudación ante caídas de red. Al finalizar, el servidor valida el hash SHA-256 del texto ensamblado, ejecuta la fragmentación semántica (800–1500 caracteres) y persiste los fragmentos en estado borrador mediante el repositorio `BookRepository`.

---

## Piezas y Responsabilidades

| Pieza (archivo/módulo) | Responsabilidad | Criterios que cubre |
|---|---|---|
| `auth.py` | Dependencia FastAPI para verificar el encabezado `X-Admin-Key` contra `settings.ADMIN_KEY`. Lanza HTTP 401 si falta o es inválido. | B8 |
| `services/fragmentador.py` | Función pura `fragmentar_texto(texto, slug)`. Divide por títulos `#`/`##`, agrupa párrafos (800–1500 chars), une bloques residuales y genera IDs correlativos. | B6 |
| `services/tagger.py` | Protocolo `Tagger` con método `async def sugerir(fragmento, libro)` e implementación `ManualTagger` tolerante a fallos. | B7 |
| `models/carga.py` | Modelos Pydantic para el transporte de partes (`ParteIn`, `FinalizarCargaIn`, `EstadoCargaOut`). | B2, B3, B4, B5 |
| `routers/admin.py` | Endpoints protegidos `/api/admin/libros` y `/api/admin/cargas/*`. Orquestación de ensamblado, hash y guardado. | B2, B3, B4, B5, B8 |
| `frontend/src/utils/particionador.js` (especificación) | Función pura `dividirTexto(texto, limite)` para corte limpio en cliente sin cortar oraciones. | B1 |

---

## Decisiones Técnicas y Alternativas Descartadas

1. **Almacenamiento de partes en tránsito: Colección MongoDB `cargas` vs. Sistema de Archivos Temporal:**
   - *Decisión:* Usar colección MongoDB `cargas` con TTL opcional o borrado al finalizar.
   - *Motivo:* Permite que el servidor sea stateless (funciona si hay múltiples workers de uvicorn) y la carga sobrevive a reinicios del servidor sin perder las partes ya recibidas.

2. **Límite máximo del servidor para partes (Tope 413):**
   - *Decisión:* Establecer un tope máximo estricto en el backend (ej: 150.000 caracteres por parte).
   - *Motivo:* Cumplir el criterio B5: el servidor no confía en el cliente. Si un atacante o cliente mal configurado envía 10 MB en una sola parte, se corta de inmediato con 413.

3. **Verificación de duplicados antes de fragmentar:**
   - *Decisión:* Comparar el hash SHA-256 resultante contra los `hash_texto` de los libros existentes en MongoDB.
   - *Motivo:* Evita procesar y duplicar fragmentos si el curador intenta subir dos veces el mismo libro.

---

## Pruebas y Dobles de Prueba

- **Sin red ni Mongo real:**
  - `test_fragmentador.py`: Casos de prueba exhaustivos con textos cortos, medianos, títulos múltiples y párrafos largos.
  - `test_tagger.py`: Verificación del protocolo y fallback ante fallos en `sugerir`.
  - `test_auth.py`: Verificación de rechazo con 401/403 ante keys ausentes o incorrectas.
  - `test_admin_cargas.py`: Test con `TestClient` de FastAPI inyectando `FakeBookRepository` y almacenamiento simulado de cargas.
- **Con cliente HTTP / Integración:**
  - Envío secuencial de 4 partes, corte simulado, reanudación con partes faltantes y verificación de hash correcto/erróneo.
