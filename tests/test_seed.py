"""
tests/test_seed.py
──────────────────
T8 — Pruebas unitarias de idempotencia para seed_from_json.py sin conexión de red.
"""
import tempfile
import json
from pathlib import Path
from seed_from_json import sembrar_datos


class MockCollection:
    def __init__(self):
        self.docs = []

    def update_one(self, filter_q, update_q, upsert=False):
        for d in self.docs:
            if all(d.get(k) == v for k, v in filter_q.items()):
                return
        if upsert and "$setOnInsert" in update_q:
            new_doc = dict(filter_q)
            new_doc.update(update_q["$setOnInsert"])
            self.docs.append(new_doc)

    def find_one(self, filter_q):
        for d in self.docs:
            if all(d.get(k) == v for k, v in filter_q.items()):
                return d
        return None

    def insert_one(self, doc):
        d = dict(doc)
        d["_id"] = "fake_id_123"
        self.docs.append(d)
        class Res:
            inserted_id = "fake_id_123"
        return Res()

    def replace_one(self, filter_q, doc, upsert=False):
        for idx, d in enumerate(self.docs):
            if all(d.get(k) == v for k, v in filter_q.items()):
                self.docs[idx] = dict(doc)
                class Res:
                    upserted_id = None
                return Res()
        if upsert:
            self.docs.append(dict(doc))
            class Res:
                upserted_id = "new_upserted_id"
            return Res()


class MockDB:
    def __init__(self):
        self.cols = {
            "libros": MockCollection(),
            "fragmentos": MockCollection(),
            "meta": MockCollection(),
        }

    def __getitem__(self, name):
        return self.cols[name]


def test_seed_idempotencia():
    """Ejecutar la siembra dos veces no duplica libros ni fragmentos."""
    db = MockDB()

    with tempfile.NamedTemporaryFile("w+", suffix=".json", delete=False, encoding="utf-8") as tmp:
        json.dump([
            {
                "id": "teoria_1900",
                "titulo": "Teoría 1900",
                "contenido": "Texto 1900",
                "tags": ["1900", "Parada KM 81"],
                "metadata": {"criterio": "Demográfico"}
            },
            {
                "id": "teoria_1903",
                "titulo": "Teoría 1903",
                "contenido": "Texto 1903",
                "tags": ["1903", "Dabbene"],
                "metadata": {"criterio": "Jurídico"}
            }
        ], tmp)
        tmp_path = Path(tmp.name)

    try:
        # Primera ejecución
        r1 = sembrar_datos(db, json_file=tmp_path)
        assert r1["libros_insertados"] == 1
        assert r1["fragmentos_insertados"] == 2
        assert len(db["libros"].docs) == 1
        assert len(db["fragmentos"].docs) == 2

        # Segunda ejecución
        r2 = sembrar_datos(db, json_file=tmp_path)
        assert r2["libros_insertados"] == 0
        assert r2["fragmentos_insertados"] == 0
        assert len(db["libros"].docs) == 1
        assert len(db["fragmentos"].docs) == 2
    finally:
        tmp_path.unlink(missing_ok=True)
