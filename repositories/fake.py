"""
repositories/fake.py
────────────────────
Implementación en memoria (FakeRepo) del protocolo BookRepository.
Permite ejecutar toda la batería de tests unitarios sin conexión a MongoDB ni red.
"""
import uuid
import re
from datetime import datetime, timezone
from models.libro import LibroIn, LibroDB, LibroOut
from models.fragmento import FragmentoDB, FragmentoOut
from repositories.comun import normalizar_cambios_fragmento
from services.tagger import normalizar_tags


def _generar_slug(titulo: str) -> str:
    """Genera un slug simple a partir de un título si no se especifica."""
    s = titulo.strip().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    s = s.strip("-")
    return s or "libro"


def _creado_utc(libro: LibroDB) -> datetime:
    """Normaliza `creado` a UTC para poder ordenar fechas naive y aware."""
    if libro.creado.tzinfo is None:
        return libro.creado.replace(tzinfo=timezone.utc)
    return libro.creado.astimezone(timezone.utc)


def _clave_orden_libro(libro: LibroDB) -> tuple[float, str]:
    """Clave de orden: creado descendente y slug ascendente."""
    return (-_creado_utc(libro).timestamp(), libro.slug)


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


class FakeBookRepository:
    """Repositorio en memoria para pruebas unitarias rápidas e independientes."""

    def __init__(
        self,
        libros: dict[str, LibroDB] | None = None,
        fragmentos: dict[str, FragmentoDB] | None = None,
        version: int = 0,
        cargas: dict[str, dict] | None = None,
    ):
        self.libros: dict[str, LibroDB] = libros if libros is not None else {}
        self.fragmentos: dict[str, FragmentoDB] = (
            fragmentos if fragmentos is not None else {}
        )
        self.version: int = version
        self.cargas: dict[str, dict] = cargas if cargas is not None else {}

    # ── Libros ─────────────────────────────────────────────────────────────
    async def listar_libros(self, estado: str | None = None) -> list[LibroDB]:
        libros = [
            libro
            for libro in self.libros.values()
            if estado is None or libro.estado == estado
        ]
        libros.sort(key=_clave_orden_libro)
        return libros

    async def listar_libros_publicados(self) -> list[LibroOut]:
        return [_a_libro_out(libro) for libro in await self.listar_libros("publicado")]

    async def obtener_libro(self, slug: str) -> LibroDB | None:
        return self.libros.get(slug)

    async def crear_libro(self, libro: LibroIn) -> str:
        slug = libro.slug or _generar_slug(libro.titulo)
        libro_id = uuid.uuid4().hex[:24]

        libro_db = LibroDB(
            _id=libro_id,
            slug=slug,
            titulo=libro.titulo,
            autor=libro.autor,
            anio=libro.anio,
            fuente_tipo=libro.fuente_tipo,
            estado="borrador",
            resumen=libro.resumen,
            temas=normalizar_tags(libro.temas),
            hash_texto=None,
            creado=datetime.now(timezone.utc),
        )
        self.libros[slug] = libro_db
        return libro_id

    async def actualizar_libro(self, slug: str, campos: dict) -> bool:
        libro = self.libros.get(slug)
        if not libro:
            return False

        datos = libro.model_dump(by_alias=True)
        datos.update(campos)
        nuevo_libro = LibroDB.model_validate(datos)

        # Si el slug cambió, actualizamos la clave en el diccionario
        if nuevo_libro.slug != slug:
            del self.libros[slug]
            self.libros[nuevo_libro.slug] = nuevo_libro
        else:
            self.libros[slug] = nuevo_libro
        return True

    async def eliminar_libro(self, slug: str) -> bool:
        if slug not in self.libros:
            return False
        del self.libros[slug]
        await self.eliminar_fragmentos(slug)
        return True

    # ── Fragmentos ─────────────────────────────────────────────────────────
    async def listar_fragmentos(self, libro_slug: str) -> list[FragmentoOut]:
        coincidentes = [
            f for f in self.fragmentos.values() if f.libro_slug == libro_slug
        ]
        coincidentes.sort(key=lambda x: x.orden)
        return [
            FragmentoOut(
                id=f.id,
                libro_slug=f.libro_slug,
                orden=f.orden,
                seccion=f.seccion,
                titulo=f.titulo,
                contenido=f.contenido,
                tags=f.tags,
                metadata=f.metadata,
                tagueo=f.tagueo,
            )
            for f in coincidentes
        ]

    async def obtener_fragmento(self, id: str) -> FragmentoDB | None:
        return self.fragmentos.get(id)

    async def guardar_fragmentos(self, fragmentos: list[FragmentoDB]) -> None:
        for f in fragmentos:
            # Normalizamos tags antes de persistir
            tags_norm = normalizar_tags(f.tags)
            f_guardado = f.model_copy(update={"tags": tags_norm})
            self.fragmentos[f.id] = f_guardado

    async def actualizar_fragmento(self, id: str, campos: dict) -> bool:
        fragmento = self.fragmentos.get(id)
        if fragmento is None or not campos:
            return False

        cambios = normalizar_cambios_fragmento(campos)
        datos = fragmento.model_dump()
        if all(datos.get(campo) == valor for campo, valor in cambios.items()):
            return False

        datos.update(cambios)
        self.fragmentos[id] = FragmentoDB.model_validate(datos)
        return True

    async def eliminar_fragmentos(self, libro_slug: str) -> int:
        a_eliminar = [
            fid
            for fid, f in self.fragmentos.items()
            if f.libro_slug == libro_slug
        ]
        for fid in a_eliminar:
            del self.fragmentos[fid]
        return len(a_eliminar)

    async def buscar_por_tags(
        self, tags: list[str], libro_slug: str | None = None
    ) -> list[FragmentoOut]:
        tags_norm = set(normalizar_tags(tags))
        resultado = []
        for f in self.fragmentos.values():
            if libro_slug is not None and f.libro_slug != libro_slug:
                continue
            if any(t in tags_norm for t in f.tags):
                resultado.append(
                    FragmentoOut(
                        id=f.id,
                        libro_slug=f.libro_slug,
                        orden=f.orden,
                        seccion=f.seccion,
                        titulo=f.titulo,
                        contenido=f.contenido,
                        tags=f.tags,
                        metadata=f.metadata,
                        tagueo=f.tagueo,
                    )
                )
        resultado.sort(key=lambda x: (x.libro_slug, x.orden))
        return resultado

    # ── Meta ───────────────────────────────────────────────────────────────
    async def obtener_version(self) -> int:
        return self.version

    async def incrementar_version(self) -> int:
        self.version += 1
        return self.version

    # ── Cargas en Tránsito ─────────────────────────────────────────────────
    async def crear_carga(self, libro_id: str, slug: str, total_partes: int = 0) -> str:
        carga_id = uuid.uuid4().hex
        self.cargas[carga_id] = {
            "carga_id": carga_id,
            "libro_id": libro_id,
            "slug": slug,
            "total_partes": total_partes,
            "partes": {},
        }
        return carga_id

    async def obtener_carga(self, carga_id: str) -> dict | None:
        return self.cargas.get(carga_id)

    async def guardar_parte_carga(
        self, carga_id: str, n: int, total: int, texto: str
    ) -> bool:
        carga = self.cargas.get(carga_id)
        if not carga:
            return False
        carga["total_partes"] = total
        carga["partes"][n] = texto
        return True

    async def eliminar_carga(self, carga_id: str) -> bool:
        if carga_id in self.cargas:
            del self.cargas[carga_id]
            return True
        return False

    async def buscar_libro_por_hash(self, hash_sha256: str) -> LibroDB | None:
        """Devuelve el primer libro cuyo hash_texto coincida, o None."""
        for libro in self.libros.values():
            if libro.hash_texto == hash_sha256:
                return libro
        return None
