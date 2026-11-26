# Informe de Verificación — Parte 02: Carga por Partes e Ingesta

**Fecha:** 2026-11-26  
**Spec:** `specs/02-carga-por-partes/spec.md`  
**Resultado Global:** APROBADA (8/8 criterios B1–B8 verificados con evidencia concreta)  
**Tests unitarios ejecutados:** 136 pasados en 2.14 s (`python -m pytest -q`)  
**Tests de frontend:** 7/7 en verde (`npm --prefix frontend test`, `node --test`)

> La suite de pytest emite 1 warning de deprecación de `anyio` proveniente de `site-packages`; no afecta al código del proyecto.

---

## Tabla de Criterios de Aceptación (B1 a B8)

| Criterio | Estado | Evidencia Concreta | Nota |
|---|---|---|---|
| **B1. División en cliente**<br>Texto de 350.000 chars y límite 100.000 → 4 partes, cortes en `\n\n`/`#`, sin superar el límite y `join` exacto. | **Cumple** | `utils/divisor.py:45-75` (`dividir_texto`)<br>`frontend/src/utils/dividirTexto.js`<br>`tests/test_divisor.py:27-43`<br>`tests/test_divisor.py:46-71`<br>`frontend/src/utils/dividirTexto.test.js:71-87` | Las versiones Python y JS generan 4 partes para 350.000 chars y preservan `''.join(partes) == texto`. Los tests cubren además cortes en títulos Markdown y fin de oración. |
| **B2. Idempotencia de partes**<br>Reenviar una misma parte responde 200 y no duplica contenido al finalizar. | **Cumple** | `routers/admin.py:84-128` (`subir_parte`)<br>`repositories/fake.py:197-205` (`guardar_parte_carga`)<br>`tests/test_admin_cargas.py:70-94`<br>`tests/test_admin_cargas.py:147-206` | El repositorio almacena por clave `n`, por lo que el reenvío sobrescribe. El test de reanudación completa verifica IDs únicos y orden correlativo sin fragmentos duplicados. |
| **B3. Reanudación tras interrupción**<br>Tras subir 2 de 4 partes, `GET` devuelve `[1, 2]` y permite enviar sólo 3 y 4. | **Cumple** | `routers/admin.py:131-151` (`consultar_estado_carga`)<br>`tests/test_admin_cargas.py:115-134`<br>`tests/test_admin_cargas.py:147-206` | `partes_recibidas` se calcula ordenando las claves recibidas. El test de 4 partes confirma `[1, 2]`, envía sólo 3 y 4 y finaliza con éxito. |
| **B4. Ensamblado y verificación SHA-256**<br>Faltan partes o hash no coincide → 400; hash duplicado → 409; no se crean fragmentos en los rechazos. | **Cumple** | `routers/admin.py:154-257` (`finalizar_carga`)<br>`tests/test_finalizar_carga.py:108-148`<br>`tests/test_finalizar_carga.py:151-185`<br>`tests/test_finalizar_carga.py:188-221`<br>`tests/test_finalizar_carga.py:227-264` | Los tests verifican 400 por partes faltantes, 400 por hash discrepante, 409 por hash duplicado y que no se persisten fragmentos en los rechazos. El camino feliz guarda `hash_texto`, fragmentos correlativos y elimina la carga temporal. |
| **B5. Tope estricto de seguridad**<br>Una parte que excede el máximo del servidor responde 413 sin procesarse. | **Cumple** | `models/carga.py:24-28` (`ParteCargaIn`)<br>`routers/admin.py:30-50` (`AdminAPIRoute`)<br>`tests/test_admin_cargas.py:97-112`<br>`tests/test_carga_modelos.py:39-44` | `ParteCargaIn` limita con `max_length=settings.MAX_PARTE_CHARS`. `AdminAPIRoute` traduce el error `string_too_long` a HTTP 413. El test envía `MAX_PARTE_CHARS + 50` y recibe 413. |
| **B6. Fragmentación semántica pura**<br>Bloques de 800–1500 chars, títulos inician sección, sin cortar frases, residuos <300 se unen e IDs correlativos. | **Cumple** | `services/fragmentador.py:70-142` (`fragmentar_texto`)<br>`tests/test_fragmentador.py:27-137` | Los 7 tests cubren IDs/orden, secciones por `#`/`##`, rango 800–1500, cierre en puntuación, fusión de residuos, texto sin títulos y párrafo gigante. |
| **B7. Tagger enchufable y resiliente**<br>Sugerencias con origen y `revisado=false`; si el tagger falla, la carga no se cancela. | **Cumple** | `services/tagger.py:49-109` (`Tagger`, `ManualTagger`, `ejecutar_tagueo_seguro`)<br>`tests/test_tagger.py:45-109`<br>`tests/test_finalizar_carga.py:266-306` | `ManualTagger` es el fallback por defecto. `ejecutar_tagueo_seguro` captura excepciones, deja tags vacíos y registra `aviso_tagueo` en metadata. El test con tagger roto finaliza con 200. |
| **B8. Seguridad en endpoints admin**<br>Sin `X-Admin-Key` o con clave incorrecta → 401 antes de la lógica de negocio. | **Cumple** | `auth.py:13-35` (`validar_admin_key`)<br>`routers/admin.py:58-63`<br>`tests/test_auth.py:36-68`<br>`tests/test_main_admin.py:53-72`<br>`tests/test_main_admin.py:77-89` | La dependencia se aplica a todo el router admin y usa `secrets.compare_digest`. Los tests cubren header ausente, vacío, incorrecto y correcto, además del preflight CORS para 5173 y 5174. |

---

## Regresión A5 — Sanitización de secretos

| Verificación | Estado | Evidencia Concreta | Nota |
|---|---|---|---|
| **A5. `_sanitizar_mensaje`**<br>La contraseña de `MONGODB_URL` no aparece en excepciones ni logs. | **Cumple** | `main.py:45-78` (`_sanitizar_mensaje`)<br>`tests/test_main_admin.py:94-142`<br>`tests/test_main_admin.py:168-218` | Reemplaza la URL completa, la contraseña literal, la decodificada (`unquote`) y la codificada (`quote(..., safe="")`). Con contraseña vacía no se hace `replace("")`. Los 5 tests de `TestSanitizarMensaje` cubren vacía, `%40`, caracteres especiales (`:` y `/`), simple y URL completa. |

---

## Conclusión

La Parte 02 satisface los 8 criterios B1–B8 del contrato de carga por partes e ingesta. La suite completa queda en **136/136 tests Python** y **7/7 tests JS** en verde. El fix de `_sanitizar_mensaje` (regresión A5) queda cubierto por 5 tests específicos y por los 2 tests de lifespan que verifican que el secreto no aparece ni en la excepción ni en el log.

**Nota de proceso:** al retomar la sesión, el fix y sus tests ya estaban implementados y en verde. No se pudo reconstruir el paso rojo original porque el repositorio Git no tiene commits (`git diff --stat` vacío); se verificó el estado final ejecutando `python -m pytest -q` y `npm --prefix frontend test`.
