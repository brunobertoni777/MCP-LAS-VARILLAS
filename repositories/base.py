"""
repositories/base.py
────────────────────
Protocolo formal BookRepository para la capa de persistencia.
Cumple con el principio de inversión de dependencias: la API, MCP
e ingesta dependen de esta interfaz abstracta.
"""
from typing import Protocol, runtime_checkable
from models.libro import LibroIn, LibroDB, LibroOut
from models.fragmento import FragmentoDB, FragmentoOut


@runtime_checkable
class BookRepository(Protocol):
    """Protocolo formal para repositorios de libros, fragmentos y metadata."""

    # ── Libros ─────────────────────────────────────────────────────────────
    async def listar_libros(self, estado: str | None = None) -> list[LibroDB]:
        """Devuelve libros ordenados por creado descendente y slug ascendente.

        Si se indica `estado`, filtra por ese valor ('borrador' o 'publicado').
        """
        ...

    async def listar_libros_publicados(self) -> list[LibroOut]:
        """Devuelve todos los libros con estado 'publicado'."""
        ...

    async def obtener_libro(self, slug: str) -> LibroDB | None:
        """Devuelve el documento completo del libro o None si no existe."""
        ...

    async def crear_libro(self, libro: LibroIn) -> str:
        """Inserta un nuevo libro en estado 'borrador'. Devuelve el id como str."""
        ...

    async def actualizar_libro(self, slug: str, campos: dict) -> bool:
        """Actualiza campos del libro identificado por slug. Devuelve True si se modificó."""
        ...

    async def eliminar_libro(self, slug: str) -> bool:
        """Elimina el libro y todos sus fragmentos asociados. Devuelve True si existía."""
        ...

    # ── Fragmentos ─────────────────────────────────────────────────────────
    async def listar_fragmentos(self, libro_slug: str) -> list[FragmentoOut]:
        """Devuelve todos los fragmentos de un libro ordenados por 'orden'."""
        ...

    async def obtener_fragmento(self, id: str) -> FragmentoDB | None:
        """Busca un fragmento por su id semántico (ej: 'slug_01')."""
        ...

    async def guardar_fragmentos(self, fragmentos: list[FragmentoDB]) -> None:
        """Inserta o actualiza fragmentos, normalizando sus tags previamente."""
        ...

    async def actualizar_fragmento(self, id: str, campos: dict) -> bool:
        """Actualiza campos de un fragmento. Devuelve True solo si hubo cambios reales."""
        ...

    async def eliminar_fragmentos(self, libro_slug: str) -> int:
        """Elimina todos los fragmentos asociados a libro_slug. Devuelve la cantidad eliminada."""
        ...

    async def buscar_por_tags(
        self, tags: list[str], libro_slug: str | None = None
    ) -> list[FragmentoOut]:
        """Busca fragmentos que contengan al menos uno de los tags dados (opcionalmente filtrando por libro)."""
        ...

    # ── Meta (Versionado de Corpus) ────────────────────────────────────────
    async def obtener_version(self) -> int:
        """Obtiene la versión actual del corpus desde la colección meta."""
        ...

    async def incrementar_version(self) -> int:
        """Incrementa atómicamente la versión del corpus y devuelve el nuevo valor."""
        ...

    # ── Cargas en Tránsito ─────────────────────────────────────────────────
    async def crear_carga(self, libro_id: str, slug: str, total_partes: int = 0) -> str:
        """Crea una sesión de carga temporal y devuelve su carga_id."""
        ...

    async def obtener_carga(self, carga_id: str) -> dict | None:
        """Obtiene el estado y las partes acumuladas de una carga en tránsito."""
        ...

    async def guardar_parte_carga(
        self, carga_id: str, n: int, total: int, texto: str
    ) -> bool:
        """Almacena o sobrescribe una parte específica de forma idempotente."""
        ...

    async def eliminar_carga(self, carga_id: str) -> bool:
        """Elimina una sesión de carga temporal tras su finalización."""
        ...

    async def buscar_libro_por_hash(self, hash_sha256: str) -> "LibroDB | None":
        """Busca un libro existente cuyo hash_texto coincida con el dado. Devuelve None si no hay duplicado."""
        ...
