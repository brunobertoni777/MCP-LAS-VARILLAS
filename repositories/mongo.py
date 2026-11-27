"""
repositories/mongo.py
─────────────────────
Implementación de MongoBookRepository utilizando pymongo.AsyncMongoClient.
Satisface el protocolo BookRepository.
"""
from typing import Any
from datetime import datetime, timezone
import re
from pymongo import ReturnDocument, ASCENDING, DESCENDING
from models.libro import LibroIn, LibroDB, LibroOut
from models.fragmento import FragmentoDB, FragmentoOut
from repositories.comun import normalizar_cambios_fragmento
from services.tagger import normalizar_tags


def _generar_slug(titulo: str) -> str:
    s = titulo.strip().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    s = s.strip("-")
    return s or "libro"


def _documento_a_libro(doc: dict) -> LibroDB:
    """Convierte un documento Mongo en LibroDB normalizando `_id` a str."""
    datos = dict(doc)
    datos["_id"] = str(datos["_id"])
    datos.pop("id", None)
    return LibroDB.model_validate(datos)


def _a_libro_out(libro: LibroDB) -> LibroOut:
    """Convierte el documento interno en su representación pública."""
    return LibroOut(
        _id=libro.id,
        slug=libro.slug,
        titulo=libro.titulo,
        autor=libro.autor,
        anio=libro.anio,
        fuente_tipo=libro.fuente_tipo,
        estado=libro.estado,
        resumen=libro.resumen,
        temas=libro.temas,
        creado=libro.creado,
    )


class MongoBookRepository:
    """Implementación asincrónica de BookRepository sobre colecciones MongoDB."""

    def __init__(self, db: Any):
        self.db = db
        self.libros = db["libros"]
        self.fragmentos = db["fragmentos"]
        self.meta = db["meta"]
        self.cargas = db["cargas"]

    async def inicializar(self) -> None:
        """Crea los índices requeridos por el contrato si no existen."""
        # Índices en libros
        await self.libros.create_index([("slug", ASCENDING)], unique=True)
        await self.libros.create_index([("estado", ASCENDING)])

        # Índices en fragmentos
        await self.fragmentos.create_index([("id", ASCENDING)], unique=True)
        await self.fragmentos.create_index(
            [("libro_id", ASCENDING), ("orden", ASCENDING)]
        )
        await self.fragmentos.create_index([("libro_slug", ASCENDING)])
        await self.fragmentos.create_index([("tags", ASCENDING)])

        # Inicializar meta.version si no existe
        await self.meta.update_one(
            {"_id": "corpus"},
            {"$setOnInsert": {"version": 0}},
            upsert=True,
        )

    # ── Libros ─────────────────────────────────────────────────────────────
    async def listar_libros(self, estado: str | None = None) -> list[LibroDB]:
        consulta = {} if estado is None else {"estado": estado}
        cursor = self.libros.find(consulta).sort(
            [("creado", DESCENDING), ("slug", ASCENDING)]
        )
        libros = []
        async for doc in cursor:
            libros.append(_documento_a_libro(doc))
        return libros

    async def listar_libros_publicados(self) -> list[LibroOut]:
        return [_a_libro_out(libro) for libro in await self.listar_libros("publicado")]

    async def obtener_libro(self, slug: str) -> LibroDB | None:
        doc = await self.libros.find_one({"slug": slug})
        if not doc:
            return None
        return _documento_a_libro(doc)

    async def crear_libro(self, libro: LibroIn) -> str:
        slug = libro.slug or _generar_slug(libro.titulo)
        doc = {
            "slug": slug,
            "titulo": libro.titulo,
            "autor": libro.autor,
            "anio": libro.anio,
            "fuente_tipo": libro.fuente_tipo,
            "estado": "borrador",
            "resumen": libro.resumen,
            "temas": normalizar_tags(libro.temas),
            "hash_texto": None,
            "creado": datetime.now(timezone.utc),
        }
        res = await self.libros.insert_one(doc)
        return str(res.inserted_id)

    async def actualizar_libro(self, slug: str, campos: dict) -> bool:
        res = await self.libros.update_one({"slug": slug}, {"$set": campos})
        return res.matched_count > 0

    async def eliminar_libro(self, slug: str) -> bool:
        res = await self.libros.delete_one({"slug": slug})
        if res.deleted_count > 0:
            await self.eliminar_fragmentos(slug)
            return True
        return False

    # ── Fragmentos ─────────────────────────────────────────────────────────
    async def listar_fragmentos(self, libro_slug: str) -> list[FragmentoOut]:
        cursor = self.fragmentos.find({"libro_slug": libro_slug}).sort("orden", ASCENDING)
        fragmentos = []
        async for doc in cursor:
            fragmentos.append(FragmentoOut.model_validate(doc))
        return fragmentos

    async def obtener_fragmento(self, id: str) -> FragmentoDB | None:
        doc = await self.fragmentos.find_one({"id": id})
        if not doc:
            return None
        return FragmentoDB.model_validate(doc)

    async def guardar_fragmentos(self, fragmentos: list[FragmentoDB]) -> None:
        for f in fragmentos:
            tags_norm = normalizar_tags(f.tags)
            f_actualizado = f.model_copy(update={"tags": tags_norm})
            data = f_actualizado.model_dump()
            await self.fragmentos.replace_one(
                {"id": f.id},
                data,
                upsert=True,
            )

    async def actualizar_fragmento(self, id: str, campos: dict) -> bool:
        if not campos:
            return False

        cambios = normalizar_cambios_fragmento(campos)
        res = await self.fragmentos.update_one({"id": id}, {"$set": cambios})
        return res.matched_count > 0 and res.modified_count > 0

    async def eliminar_fragmentos(self, libro_slug: str) -> int:
        res = await self.fragmentos.delete_many({"libro_slug": libro_slug})
        return res.deleted_count

    async def buscar_por_tags(
        self, tags: list[str], libro_slug: str | None = None
    ) -> list[FragmentoOut]:
        tags_norm = normalizar_tags(tags)
        query: dict[str, Any] = {"tags": {"$in": tags_norm}}
        if libro_slug is not None:
            query["libro_slug"] = libro_slug

        cursor = self.fragmentos.find(query).sort([("libro_slug", ASCENDING), ("orden", ASCENDING)])
        resultado = []
        async for doc in cursor:
            resultado.append(FragmentoOut.model_validate(doc))
        return resultado

    # ── Meta ───────────────────────────────────────────────────────────────
    async def obtener_version(self) -> int:
        doc = await self.meta.find_one({"_id": "corpus"})
        return doc.get("version", 0) if doc else 0

    async def incrementar_version(self) -> int:
        doc = await self.meta.find_one_and_update(
            {"_id": "corpus"},
            {"$inc": {"version": 1}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return doc.get("version", 1)

    # ── Cargas en Tránsito ─────────────────────────────────────────────────
    async def crear_carga(self, libro_id: str, slug: str, total_partes: int = 0) -> str:
        import uuid
        carga_id = uuid.uuid4().hex
        await self.cargas.insert_one({
            "_id": carga_id,
            "carga_id": carga_id,
            "libro_id": libro_id,
            "slug": slug,
            "total_partes": total_partes,
            "partes": {},
        })
        return carga_id

    async def obtener_carga(self, carga_id: str) -> dict | None:
        doc = await self.cargas.find_one({"_id": carga_id})
        return doc

    async def guardar_parte_carga(
        self, carga_id: str, n: int, total: int, texto: str
    ) -> bool:
        res = await self.cargas.update_one(
            {"_id": carga_id},
            {"$set": {"total_partes": total, f"partes.{n}": texto}}
        )
        return res.matched_count > 0

    async def eliminar_carga(self, carga_id: str) -> bool:
        res = await self.cargas.delete_one({"_id": carga_id})
        return res.deleted_count > 0

    async def buscar_libro_por_hash(self, hash_sha256: str) -> "LibroDB | None":
        """Busca un libro por su hash_texto SHA-256. Devuelve None si no hay duplicado."""
        doc = await self.libros.find_one({"hash_texto": hash_sha256})
        if not doc:
            return None
        return _documento_a_libro(doc)
