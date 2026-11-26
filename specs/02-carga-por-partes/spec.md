# Spec 02 — Carga por partes e Ingesta
# Taller MCP 3 · Las Varillas Digital

**Estado:** BORRADOR — para revisión y clarificación  
**Criterios cubiertos:** B1 · B2 · B3 · B4 · B5 · B6 · B7 · B8  
**Precondición:** `specs/01-mongodb` verificada y aprobada.  
**Postcondición:** Ingesta robusta de archivos `.txt`, particionados en el cliente, ensamblados con hash SHA-256 en el servidor, fragmentados semánticamente y listos para revisión/publicación.

---

## Objetivo

Permitir que el backoffice cargue libros completos en formato `.txt` UTF-8 sin saturar la red ni la memoria del servidor, dividiendo el transporte en partes secuenciales de ~100.000 caracteres con capacidad de reanudación e idempotencia. Una vez ensamblado y verificado el hash SHA-256 del texto original, el backend realiza la fragmentación semántica en bloques de 800 a 1500 caracteres, respetando títulos `#` y límites de oraciones, aplicando opcionalmente el protocolo enchufable de sugerencia de tags (`Tagger`) de forma resiliente y no bloqueante.

---

## Historias de Usuario

- **Como curador/administrador**, quiero subir un archivo `.txt` de un libro grande y ver el progreso en tiempo real para no preocuparme si la conexión se interrumpe, pudiendo reanudar desde la parte donde se cortó.
- **Como administrador**, quiero que el sistema garantice la integridad exacta del texto mediante SHA-256 para estar seguro de que ninguna parte se perdió o corrompió en el transporte.
- **Como agente/lector**, quiero que los fragmentos de los libros estén delimitados por secciones y párrafos naturales (800–1500 chars) y nunca cortados a mitad de una frase, para poder leer y citar contexto coherente.
- **Como operador**, quiero que las rutas de carga y administración estén protegidas por clave de administrador (`X-Admin-Key`) para evitar modificaciones no autorizadas.

---

## Criterios de Aceptación (B1 a B8)

- **B1 (División en cliente):**  
  Dado un texto `.txt` de 350.000 caracteres y un límite de 100.000 caracteres, cuando la función pura del frontend `dividirTexto(texto, limite)` lo procesa, entonces genera 4 partes cortadas exclusivamente en límites de párrafo (`\n\n`) o de títulos (`#`), ninguna parte supera el límite, nunca corta a mitad de una frase y la concatenación exacta de las 4 partes es idéntica al texto original (`original === partes.join('')`).

- **B2 (Idempotencia de partes):**  
  Dado que la parte 2 de una carga se envía dos veces al endpoint `PUT /api/admin/cargas/{carga_id}/partes/2`, cuando se finaliza la carga, el texto ensamblado no tiene contenido duplicado y el backend responde con código 200 en ambos envíos.

- **B3 (Reanudación tras interrupción):**  
  Dado un corte de conexión tras haber subido exitosamente 2 de 4 partes, cuando el cliente consulta `GET /api/admin/cargas/{carga_id}`, el backend responde con la lista de partes recibidas (`partes_recibidas: [1, 2]`), permitiendo reanudar enviando únicamente las partes 3 y 4.

- **B4 (Ensamblado y Verificación de Hash SHA-256):**  
  Dado un intento de finalización con `POST /api/admin/cargas/{carga_id}/finalizar`, si falta alguna parte de la secuencia o el hash SHA-256 proporcionado por el cliente no coincide con el SHA-256 del texto ensamblado en el servidor, el backend responde con código de error (400/422), rechaza la operación y no crea ningún fragmento. Asimismo, si el hash coincide con el `hash_texto` de un libro ya registrado, se rechaza o avisa para evitar duplicados.

- **B5 (Tope estricto de seguridad del servidor):**  
  Dada una petición `PUT /api/admin/cargas/{carga_id}/partes/{n}` cuyo cuerpo exceda el tope de seguridad del backend (límite máximo configurado por parte, ej: 150.000 caracteres o bytes equivalentes), el servidor rechaza la petición inmediatamente con código HTTP `413 Payload Too Large`, sin procesar ni almacenar la parte.

- **B6 (Fragmentación semántica pura):**  
  Dado el texto completo ensamblado, cuando se ejecuta `fragmentar_texto(texto, slug)`, los fragmentos resultantes cumplen:
  1. Miden entre ~800 y 1500 caracteres (salvo la última sección de un capítulo que sea más breve).
  2. Los títulos que empiezan con `#` o `##` inician obligatoriamente un nuevo fragmento con su respectiva `seccion`.
  3. Nunca terminan a mitad de una frase (cortan en `.` `!` `?` o `\n\n`).
  4. Los fragmentos residuales demasiado cortos (< 300 caracteres) se unen con su fragmento vecino.
  5. Cada fragmento tiene `id: f"{slug}_{orden:02d}"` y `orden` correlativo (1, 2, 3...).

- **B7 (Protocolo Tagger enchufable y resiliente):**  
  Dado un `Tagger` configurado en el sistema, cuando procesa fragmentos:
  1. Si genera sugerencias, se guardan con `tagueo.origen = <estrategia>` y `tagueo.revisado = false`.
  2. Si el tagger falla o lanza una excepción, el fragmento se guarda sin tags con aviso, la carga **no se cancela ni se bloquea**, y el proceso concluye exitosamente con `ManualTagger` por defecto.

- **B8 (Seguridad en endpoints Admin):**  
  Dada cualquier petición a las rutas `/api/admin/*`, si el encabezado `X-Admin-Key` está ausente o no coincide con la clave configurada en `ADMIN_KEY`, el servidor rechaza la petición con código HTTP `401 Unauthorized` o `403 Forbidden` antes de ejecutar cualquier lógica de negocio.

---

## Contrato de Endpoints y Datos

### Estado de sesión de carga en servidor
Para no mezclar libros incompletos con el catálogo, las partes en tránsito viven en una estructura temporal o colección `cargas`:
```json
{
  "_id": "carga_uuid",
  "libro_id": "libro_id_mongo",
  "slug": "debates-origen",
  "total_partes": 4,
  "partes": {
    "1": "texto de la parte 1...",
    "2": "texto de la parte 2..."
  },
  "estado": "en_progreso|finalizada",
  "creado": "ISODate"
}
```

### Endpoints
1. `POST /api/admin/libros`
   - Header: `X-Admin-Key: <clave>`
   - Body: `LibroIn` (`{titulo, autor, anio, fuente_tipo, slug?, resumen?, temas?}`)
   - Response `201`: `{"libro_id": str, "slug": str, "carga_id": str}`
2. `PUT /api/admin/cargas/{carga_id}/partes/{n}`
   - Header: `X-Admin-Key: <clave>`
   - Body: `{"total": int, "texto": str}`
   - Response `200`: `{"ok": true, "parte": n, "recibidas": int, "total": int}`
   - Error `413`: Parte excede límite máximo del servidor.
3. `GET /api/admin/cargas/{carga_id}`
   - Header: `X-Admin-Key: <clave>`
   - Response `200`: `{"carga_id": str, "total_partes": int, "partes_recibidas": [1, 2]}`
4. `POST /api/admin/cargas/{carga_id}/finalizar`
   - Header: `X-Admin-Key: <clave>`
   - Body: `{"hash_sha256": str}`
   - Response `200`: `{"ok": true, "libro_id": str, "slug": str, "fragmentos_creados": int}`
   - Error `400`: Faltan partes o el hash no coincide.
   - Error `409`: Conflicto si el hash ya existe en la base de datos.

---

## Fuera de Alcance

- Interfaz visual de usuario y Backoffice en React (se implementa en la Parte 03).
- Modelos de IA complejos o LLM local para auto-tagueo (se provee `ManualTagger` y la interfaz abstracta `Tagger`).
- Modificación del catálogo público o endpoints de lectura (`GET /api/libros`).
