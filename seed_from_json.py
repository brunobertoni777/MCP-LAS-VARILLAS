"""
seed_from_json.py
─────────────────
Script de siembra inicial idempotente desde fundacion.json hacia MongoDB.
Carga el primer libro 'Fundación de Las Varillas' con sus fragmentos asociados
y garantiza que meta.version exista.
"""
import os
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from config import settings
from db import get_db_sync
from services.tagger import normalizar_tags

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("seed")

SLUG_LIBRO = "fundacion-las-varillas"
BASE_DIR = Path(__file__).resolve().parent
JSON_PATH = BASE_DIR / "fundacion.json"


def sembrar_datos(db, json_file: Path | str = JSON_PATH) -> dict:
    """
    Ejecuta la siembra de datos de forma idempotente.
    Retorna un diccionario con el conteo de elementos insertados/actualizados.
    """
    libros_col = db["libros"]
    fragmentos_col = db["fragmentos"]
    meta_col = db["meta"]

    # 1. Asegurar documento de versionado en meta
    meta_col.update_one(
        {"_id": "corpus"},
        {"$setOnInsert": {"version": 0}},
        upsert=True,
    )

    if not os.path.exists(json_file):
        logger.error(f"Archivo no encontrado: {json_file}")
        return {"libros_insertados": 0, "fragmentos_insertados": 0}

    with open(json_file, "r", encoding="utf-8") as f:
        docs = json.load(f)

    # 2. Libro raíz
    libro_existente = libros_col.find_one({"slug": SLUG_LIBRO})
    libros_insertados = 0

    if libro_existente:
        logger.info(f"El libro '{SLUG_LIBRO}' ya existe, omitiendo inserción.")
        libro_id = str(libro_existente["_id"])
    else:
        doc_libro = {
            "slug": SLUG_LIBRO,
            "titulo": "Fundación de Las Varillas",
            "autor": "Varios autores",
            "anio": 2024,
            "fuente_tipo": "primaria",
            "estado": "borrador",
            "resumen": "Recopilación de teorías sobre el origen histórico de la ciudad.",
            "temas": normalizar_tags(["fundacion", "historia", "las varillas"]),
            "hash_texto": None,
            "creado": datetime.now(timezone.utc),
        }
        res_libro = libros_col.insert_one(doc_libro)
        libro_id = str(res_libro.inserted_id)
        libros_insertados = 1
        logger.info(f"Libro '{SLUG_LIBRO}' insertado con ID: {libro_id}")

    # 3. Fragmentos
    fragmentos_insertados = 0
    for idx, d in enumerate(docs, start=1):
        frag_id = f"fundacion_{idx:02d}"
        tags_norm = normalizar_tags(d.get("tags", []))
        metadata = dict(d.get("metadata", {}))
        metadata["id_original"] = d.get("id", "")

        doc_frag = {
            "id": frag_id,
            "libro_id": libro_id,
            "libro_slug": SLUG_LIBRO,
            "orden": idx,
            "seccion": d.get("titulo", ""),
            "titulo": d.get("titulo", ""),
            "contenido": d.get("contenido", ""),
            "tags": tags_norm,
            "metadata": metadata,
            "tagueo": {
                "origen": "manual",
                "revisado": True,
            },
        }

        # Upsert por el campo id único del fragmento
        res = fragmentos_col.replace_one(
            {"id": frag_id},
            doc_frag,
            upsert=True,
        )
        if res.upserted_id is not None:
            fragmentos_insertados += 1

    logger.info(
        f"Siembra finalizada: Libros insertados: {libros_insertados}, "
        f"fragmentos insertados: {fragmentos_insertados}"
    )
    return {
        "libros_insertados": libros_insertados,
        "fragmentos_insertados": fragmentos_insertados,
    }


def main():
    try:
        db = get_db_sync()
        sembrar_datos(db)
    except Exception as e:
        logger.error(f"Error durante la siembra: {e}")
        raise


if __name__ == "__main__":
    main()
