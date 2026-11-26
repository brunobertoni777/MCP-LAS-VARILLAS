# Informe de Verificación — Parte 01: Base de Datos MongoDB

**Fecha:** 2026-11-19  
**Spec:** `specs/01-mongodb/spec.md`  
**Resultado Global:** APROBADA (6/6 criterios verificados con evidencia concreta)  
**Tests unitarios ejecutados:** 79 pasados en 0.47s (`pytest tests/ -v`)

---

## Tabla de Criterios de Aceptación (A1 a A6)

| Criterio | Estado | Evidencia Concreta | Nota |
|---|---|---|---|
| **A1. Siembra idempotente**<br>Dado Mongo vacío, cuando ejecuto la siembra, hay 1 libro y 5 fragmentos; si la ejecuto otra vez, siguen siendo 1 y 5. | **Cumple** | `tests/test_seed.py:77-104` (`test_seed_idempotencia`)<br>`seed_from_json.py:27-108` | La prueba ejecuta dos veces consecutivas `sembrar_datos`: en la 1° inserta 1 libro y N fragmentos; en la 2° inserta 0 libros y 0 fragmentos manteniendo idéntico estado. |
| **A2. Normalización de tags**<br>Dado un fragmento con tags `["Ferrocarril", "  ferrocarril ", "Estación"]`, cuando se guarda, quedan `["ferrocarril", "estacion"]`. | **Cumple** | `services/tagger.py:22-38` (`normalizar_tags`)<br>`tests/test_modelos.py:24-33` (`test_normalizar_tags_ejemplo_del_contrato`)<br>`tests/test_repositorio_fake.py:90-104` | La función pura y el guardado en repositorio normalizan minúsculas, quitan diacríticos y diéresis, quitan espacios en extremos y eliminan duplicados preservando primer orden de aparición. |
| **A3. Visibilidad por estado**<br>Dado un libro en borrador, cuando se consulta el catálogo, no aparece; al publicarlo aparece y `meta.version` aumenta en 1. | **Cumple** | `repositories/fake.py:37-55` (`listar_libros_publicados`)<br>`tests/test_repositorio_fake.py:20-56` (`test_crear_y_listar_libro`, `test_publicar_libro`) | Los libros se crean por defecto con `estado: "borrador"`. Solo se exponen en `listar_libros_publicados` cuando el estado es `"publicado"`. |
| **A4. MCP y Hot-reload de versión**<br>Dado el MCP en ejecución, cuando se publica un libro, `meta.version` incrementa atómicamente para su detección sin reiniciar. | **Cumple** | `repositories/base.py:53-57`<br>`repositories/fake.py:165-171`<br>`repositories/mongo.py:141-149`<br>`tests/test_repositorio_fake.py:157-166` | Métodos `obtener_version()` e `incrementar_version()` implementados y testeados; en Mongo usan `$inc: {"version": 1}` atómico con `ReturnDocument.AFTER`. |
| **A5. Validación rápida y sin secretos**<br>Dado `MONGODB_URL` inválida o faltante, el backend falla rápido indicando qué variable revisar y sin imprimir contraseñas o `ADMIN_KEY`. | **Cumple** | `config.py:15-28` (`Settings`, `SecretStr`)<br>`tests/test_config.py:108-168` (`test_error_claro_si_falta_mongodb_url`, `test_admin_key_es_secret_str`, etc.) | `pydantic-settings` valida al arranque la presencia de campos obligatorios. `SecretStr` enmascara claves en `repr()`, `str()` y serializaciones. |
| **A6. Repositorio desacoplado y testeable sin red**<br>Los tests del repositorio corren sin Mongo (con `FakeBookRepository`) y satisfacen la misma interfaz del protocolo `BookRepository`. | **Cumple** | `repositories/base.py:13-58` (`BookRepository`)<br>`repositories/fake.py:25-171`<br>`tests/test_repositorio_fake.py:1-180` (11 tests)<br>`tests/test_protocolo.py:11-25` (2 tests) | 100% de los tests unitarios corren en memoria sin abrir sockets ni requerir servicio MongoDB levantado. |

---

## Conclusión

La Parte 01 satisface todos los requisitos del contrato de persistencia y SDD. Queda lista y congelada como base para la Parte 02.
