# verificacion.md — Parte 04: Backoffice

**Spec:** `specs/04-backoffice/spec.md`
**Fecha:** 2026-11-30
**Alcance verificado:** `backoffice/` (Vite + React, puerto 5174).
**Fuera de alcance:** `frontend/`, backend, `server.py`, `CLAUDE.md` (sin cambios en esta parte).

> Convención de estado: `Cumple` · `Parcial` · `Falta` · `Sin verificar`.
> Un criterio con lógica automatizada pero sin recorrido manual contra Mongo real
> se registra como **`Cumple (lógica, con fake)`**; su verificación manual queda
> **`Sin verificar`** y así se declara en la tabla.

---

## Resultado de las suites

| Comando | Resultado |
|---|---|
| `npm --prefix backoffice test` | **97 tests, 97 pass, 0 fail** (≈1,1 s) |
| `npm --prefix backoffice run build` | **OK**, 54 módulos transformados, `dist/` generado (≈2 s) |
| `python -m pytest -q` (no regresión) | **275 passed** (≈10,8 s) |

No se agregaron dependencias, no se tocó `frontend/`, el backend ni `server.py`.

---

## Tabla de criterios

| Criterio | Estado lógico | Estado manual | Evidencia |
|---|---|---|---|
| **C1** Vista previa del archivo | **Cumple** | **Sin verificar** | `backoffice/src/carga/archivo.js:46` (`analizarArchivo`), `backoffice/src/componentes/VistaPreviaArchivo.jsx`, `backoffice/test/archivo.test.js` |
| **C2** Envío por partes, progreso, reintento y reanudación | **Cumple** | **Sin verificar** | `backoffice/src/carga/maquinaCarga.js`, `backoffice/src/carga/ejecutarCarga.js`, `backoffice/src/hooks/useCargaLibro.js`, `backoffice/test/maquinaCarga.test.js`, `backoffice/test/ejecutarCarga.test.js`, `backoffice/test/useCargaLibro.test.js` |
| **C3** Revisión y edición de fragmentos | **Cumple (lógica, con fake)** | **Sin verificar** | `backoffice/src/revision/maquinaRevision.js:67` (`construirPatch`), `:94` (`etiquetaRevision`), `backoffice/src/revision/controladorRevision.js`, `backoffice/src/pantallas/PantallaRevision.jsx:122`, `backoffice/src/componentes/EditorTags.jsx:9`, `backoffice/src/componentes/EditorMetadata.jsx:12`, `backoffice/test/revision.test.js` |
| **C4** Publicar, despublicar y eliminar | **Parcial** | **Sin verificar** | `backoffice/src/libros/accionesLibro.js:53`, `backoffice/src/pantallas/PantallaLibros.jsx:25`, `backoffice/src/pantallas/PantallaPublicar.jsx:16`, `backoffice/test/accionesLibro.test.js`. **Parcial:** el punto 1 de C4 pide “permite editar el resumen” y la spec 03 no expone un endpoint de actualización de libro; el resumen se muestra en modo lectura y la limitación está documentada. |
| **C5** Acceso con clave válida | **Cumple** | **Sin verificar** | `backoffice/src/token/proveedorToken.js:18`, `backoffice/src/pantallas/PantallaClave.jsx`, `backoffice/src/api/cliente.js:29`, `backoffice/test/token.test.js`, `backoffice/test/api.test.js` |

---

## Evidencia por criterio

### C1 — Vista previa antes de cargar

- `analizarArchivo()` es pura (sin DOM): devuelve nombre, bytes, tamaño legible,
  `totalPartes` con `dividirTexto` y `avisoCodificacion` para BOM/`\uFFFD`.
- Rechaza nombres sin `.txt` y texto vacío con mensajes en español.
- `join("")` de las partes es idéntico al texto original (mismo criterio B1).
- Tests: `backoffice/test/archivo.test.js`.

### C2 — Carga por partes

- Reducer puro con invariantes (`enviadas <= total`, nunca decrece, `completado`
  solo desde `finalizando`).
- Orquestador con dependencias inyectadas: reintentos 500/1000/2000 ms solo
  para errores transitorios; `413`/`400`/`422` pausan; reanudación envía solo
  las partes pendientes; hash SHA-256 del texto completo antes de finalizar.
- Tests: `maquinaCarga.test.js`, `ejecutarCarga.test.js`, `useCargaLibro.test.js`.

### C3 — Revisión

- `construirPatch()` envía solo los campos modificados (título, contenido, tags,
  metadata y `tagueo.revisado`).
- Editar metadata envía el objeto completo; tags se envían como array resultante;
  marcar revisado envía solo `{ tagueo: { revisado: true } }`.
- Un error (`422`, `404`, `401`) conserva los valores editados y muestra el
  mensaje; la respuesta `{ fragmento, version }` actualiza el fragmento mostrado.
- La pantalla lista los fragmentos por `orden`, muestra el texto como texto plano
  (`whiteSpace: "pre-wrap"`, sin `dangerouslySetInnerHTML`) y distingue
  **Sugerido** de **Revisado** con `etiquetaRevision()`.
- `EditorTags` agrega/quita chips; `EditorMetadata` edita pares clave/valor y
  valida claves repetidas.
- Tests: `backoffice/test/revision.test.js` (incluye conversión metadata ↔ pares).

### C4 — Publicar / despublicar / eliminar

- `crearAccionesLibro()` inyecta API, confirmación, recarga y salida a la clave.
- Publicar y despublicar piden confirmación; eliminar advierte explícitamente
  que se borran el libro y **todos sus fragmentos**.
- Cancelar no invoca la API.
- Tras una mutación exitosa se refresca siempre desde `listarLibros` (fuente de
  verdad del servidor), nunca de forma optimista.
- Un `409`/`404` muestra el `detail` del backend y conserva la lista; un `401`
  vuelve a la pantalla de clave.
- La pantalla `PantallaPublicar` muestra el resumen en modo lectura antes de
  confirmar.
- **Limitación:** no existe endpoint para editar el resumen de un libro ya
  creado; C4.1 queda parcial en ese punto (documentado también en
  `specs/04-backoffice/plan.md`).
- Tests: `backoffice/test/accionesLibro.test.js`.

### C5 — Clave

- La clave vive solo en `sessionStorage` (`lasvarillas.adminKey`), nunca en
  `localStorage`, en el código ni en logs.
- Sin clave, la capa de API lanza `ErrorAPI` 401 y **no** llama a `fetch`.
- `token.test.js` y `api.test.js` verifican guardar/leer/olvidar y los errores.

---

## Verificación manual (pendiente de entorno)

No se pudo ejecutar en esta sesión porque **no hay MongoDB escuchando en
`127.0.0.1:27017`** ni `mongod`/Docker instalados. Los pasos quedan listos para
repetir cuando el entorno esté disponible:

```powershell
# 1. MongoDB local (o ajustar MONGODB_URL en .env)
docker run -d --name mongo-lv -p 27017:27017 mongo:7

# 2. Datos y backend
python seed_from_json.py
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000

# 3. Backoffice
npm --prefix backoffice install
npm --prefix backoffice run dev   # http://localhost:5174
```

| Criterio | Recorrido manual | Resultado |
|---|---|---|
| C1 | Elegir un `.txt` real, uno con `\uFFFD` y uno `.pdf` | **Sin verificar** |
| C2 | Subir un `.txt` > límite, cortar la red a mitad, recargar y reanudar | **Sin verificar** |
| C3 | Editar título/tags/metadata de un fragmento, guardar, recargar el libro y comprobar persistencia y “sugerido/revisado” | **Sin verificar** |
| C4 | Publicar, despublicar y eliminar un libro de prueba; probar `409` al publicar sin fragmentos y cancelar una confirmación | **Sin verificar** |
| C5 | Abrir sin clave, con clave incorrecta y con la correcta; buscar la clave en `dist/` | **Sin verificar** |

---

## Comprobaciones estáticas

| Comprobación | Resultado |
|---|---|
| `dangerouslySetInnerHTML` en `backoffice/src/` | **No hay** |
| `localStorage` en `backoffice/src/` | **No hay** (solo se menciona en un comentario de `proveedorToken.js`) |
| `fetch(` fuera de `src/api/cliente.js` | **No hay** |
| `ADMIN_KEY` / `MONGODB_URL` en `backoffice/` | **No hay** |
| Secretos en `dist/` | La clave no está en el bundle; solo el nombre de la variable de almacenamiento |
| `frontend/`, backend, `server.py`, `CLAUDE.md` | **Sin cambios** |

---

## Decisiones no obvias (propuestas para `CLAUDE.md`, sin aplicar)

1. **Alias compartido:** `backoffice/vite.config.js` declara
   `@compartido` → `../frontend/src`. `dividirTexto` se importa, no se copia.
   Los tests usan la ruta relativa porque corren con `node --test`, sin Vite.
2. **Token en `sessionStorage`:** clave `lasvarillas.adminKey`; se borra al
   cerrar la pestaña y se puede olvidar desde la UI. Nunca `localStorage`.
3. **Navegación por estado:** `App.jsx` usa `vista` (`libros` / `nuevo` /
   `revision`) sin `react-router`; no hay URLs profundas en esta parte.
4. **N+1 aceptado:** la lista admin no trae la cantidad de fragmentos; la
   cantidad se conoce al abrir el detalle de cada libro. No hay caché en esta
   parte.
5. **Sin edición de resumen:** la spec 03 no expone `PATCH` de libro. El resumen
   se define al crear y se muestra en modo lectura al publicar. Si se necesita
   editarlo, requiere una spec de backend.
6. **Texto plano en revisión:** el contenido de un fragmento nunca se interpreta
   como HTML; se pinta con `whiteSpace: "pre-wrap"`.
7. **Sin router ni librería de UI:** cuatro pantallas y componentes nativos,
   coherente con el plan de la Parte 04.
