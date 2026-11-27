"""
routers/admin.py
────────────────
Endpoints de administración para gestión de libros y cargas por partes (/api/admin/*).
Cubre los Criterios B2, B3, B4, B5, B7 y B8, y C1/C2 de la Parte 03:
- GET /api/admin/libros: listado de borradores y publicados.
- GET /api/admin/libros/{slug}: detalle del libro con sus fragmentos.
- POST /api/admin/libros: registra libro borrador y devuelve carga_id.
- PUT /api/admin/cargas/{carga_id}/partes/{n}: recepción idempotente con tope 413.
- GET /api/admin/cargas/{carga_id}: consulta de partes recibidas para reanudar.
- POST /api/admin/cargas/{carga_id}/finalizar: ensamblado, hash SHA-256, fragmentación e ingesta.
"""
import hashlib
from typing import Any, Literal
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute

from auth import validar_admin_key
from models.fragmento import FragmentoDB, FragmentoIn
from models.libro import LibroAdminOut, LibroDB, LibroIn
from models.carga import IniciarCargaOut, ParteCargaIn, EstadoCargaOut, FinalizarCargaIn
from models.respuestas import (
    EliminarLibroOut,
    FragmentoEditadoOut,
    LibroDetalleAdminOut,
    TransicionLibroOut,
)
from repositories.base import BookRepository
from routers.deps import get_repo
from routers.presentadores import fragmento_out, libro_admin_out
from services.fragmentador import fragmentar_texto
from services.tagger import ManualTagger, ejecutar_tagueo_seguro

# Tagger activo — sobreescribible en tests para simular fallos (B7).
_tagger_activo = ManualTagger()


class AdminAPIRoute(APIRoute):
    """
    Ruta personalizada para interceptar errores de validación y responder
    HTTP 413 Payload Too Large si una parte de texto excede el límite (Criterio B5).
    """
    def get_route_handler(self):
        original_handler = super().get_route_handler()

        async def custom_handler(request: Request) -> Any:
            try:
                return await original_handler(request)
            except RequestValidationError as exc:
                for err in exc.errors():
                    if "texto" in err.get("loc", ()) and err.get("type") == "string_too_long":
                        raise HTTPException(
                            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                            detail="La parte enviada excede el límite máximo permitido por el servidor.",
                        )
                raise

        return custom_handler


router = APIRouter(
    prefix="/api/admin",
    tags=["admin"],
    route_class=AdminAPIRoute,
    dependencies=[Depends(validar_admin_key)],                                                 
)


def _construir_campos_patch(fragmento: FragmentoDB, cambios: dict) -> dict:
    """Aplica el merge de `tagueo` y fuerza `origen="manual"` si se envían tags."""
    campos = dict(cambios)
    tagueo_patch = campos.pop("tagueo", None)

    if tagueo_patch is not None or "tags" in campos:
        tagueo_actual = fragmento.tagueo.model_dump()
        if tagueo_patch:
            tagueo_actual.update(tagueo_patch)
        if "tags" in campos:
            tagueo_actual["origen"] = "manual"
        campos["tagueo"] = tagueo_actual

    return campos


@router.get("/libros", response_model=list[LibroAdminOut])
async def listar_libros_admin(
    repo: BookRepository = Depends(get_repo),
) -> list[LibroAdminOut]:
    """Devuelve todos los libros (borradores y publicados) para el backoffice."""
    libros = await repo.listar_libros()
    return [libro_admin_out(libro) for libro in libros]


async def _obtener_libro_o_404(slug: str, repo: BookRepository) -> LibroDB:
    """Devuelve el libro o responde 404 si no existe."""
    libro = await repo.obtener_libro(slug)
    if libro is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Libro no encontrado.",
        )
    return libro


@router.get("/libros/{slug}", response_model=LibroDetalleAdminOut)
async def obtener_libro_admin(
    slug: str,
    repo: BookRepository = Depends(get_repo),
) -> LibroDetalleAdminOut:
    """Devuelve el libro y sus fragmentos ordenados por `orden`."""
    libro = await _obtener_libro_o_404(slug, repo)

    fragmentos = await repo.listar_fragmentos(slug)
    return LibroDetalleAdminOut(
        libro=libro_admin_out(libro),
        fragmentos=fragmentos,
    )


@router.patch("/fragmentos/{fragmento_id}", response_model=FragmentoEditadoOut)
async def actualizar_fragmento_admin(
    fragmento_id: str,
    cambios_in: FragmentoIn,
    repo: BookRepository = Depends(get_repo),
) -> FragmentoEditadoOut:
    """Edita parcialmente un fragmento y versiona el corpus si corresponde."""
    fragmento = await repo.obtener_fragmento(fragmento_id)
    if fragmento is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Fragmento no encontrado.",
        )

    libro = await repo.obtener_libro(fragmento.libro_slug)
    if libro is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Fragmento no encontrado.",
        )

    campos = _construir_campos_patch(
        fragmento,
        cambios_in.model_dump(exclude_unset=True),
    )

    cambio_real = await repo.actualizar_fragmento(fragmento_id, campos)

    if cambio_real and libro.estado == "publicado":
        version = await repo.incrementar_version()
    else:
        version = await repo.obtener_version()

    fragmento_actualizado = await repo.obtener_fragmento(fragmento_id)
    if fragmento_actualizado is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="No se pudo releer el fragmento actualizado.",
        )

    return FragmentoEditadoOut(
        fragmento=fragmento_out(fragmento_actualizado),
        version=version,
    )


async def _transicionar_libro(
    slug: str,
    repo: BookRepository,
    *,
    estado: Literal["borrador", "publicado"],
) -> TransicionLibroOut:
    """Cambia el estado del libro y suma +1 a `meta.version` (solo en transición real)."""
    await repo.actualizar_libro(slug, {"estado": estado})
    version = await repo.incrementar_version()
    return TransicionLibroOut(ok=True, slug=slug, estado=estado, version=version)


@router.post("/libros/{slug}/publicar", response_model=TransicionLibroOut)
async def publicar_libro(
    slug: str,
    repo: BookRepository = Depends(get_repo),
) -> TransicionLibroOut:
    """Publica un libro en borrador con al menos un fragmento; `meta.version` +1."""
    libro = await _obtener_libro_o_404(slug, repo)
    if libro.estado == "publicado":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El libro ya está publicado.",
        )

    fragmentos = await repo.listar_fragmentos(slug)
    if not fragmentos:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No se puede publicar un libro sin fragmentos.",
        )

    return await _transicionar_libro(slug, repo, estado="publicado")


@router.post("/libros/{slug}/despublicar", response_model=TransicionLibroOut)
async def despublicar_libro(
    slug: str,
    repo: BookRepository = Depends(get_repo),
) -> TransicionLibroOut:
    """Vuelve un libro publicado a borrador; `meta.version` +1."""
    libro = await _obtener_libro_o_404(slug, repo)
    if libro.estado == "borrador":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El libro ya está en borrador.",
        )

    return await _transicionar_libro(slug, repo, estado="borrador")


@router.delete("/libros/{slug}", response_model=EliminarLibroOut)
async def eliminar_libro_admin(
    slug: str,
    repo: BookRepository = Depends(get_repo),
) -> EliminarLibroOut:
    """Elimina un libro y todos sus fragmentos; `meta.version` +1 si estaba publicado."""
    libro = await _obtener_libro_o_404(slug, repo)
    estaba_publicado = libro.estado == "publicado"

    await repo.eliminar_libro(slug)

    if estaba_publicado:
        version = await repo.incrementar_version()
    else:
        version = await repo.obtener_version()

    return EliminarLibroOut(ok=True, slug=slug, version=version)


@router.post("/libros", response_model=IniciarCargaOut, status_code=status.HTTP_201_CREATED)
async def crear_libro_borrador(
    libro_in: LibroIn,
    repo: BookRepository = Depends(get_repo),
) -> IniciarCargaOut:
    """Crea un nuevo libro en estado borrador y genera una sesión de carga."""
    libro_id = await repo.crear_libro(libro_in)
    libro = await repo.obtener_libro(libro_in.slug or "")
    slug_final = libro.slug if libro else (libro_in.slug or "libro")

    carga_id = await repo.crear_carga(libro_id=libro_id, slug=slug_final)
    return IniciarCargaOut(
        libro_id=libro_id,
        slug=slug_final,
        carga_id=carga_id,
    )


@router.put("/cargas/{carga_id}/partes/{n}")
async def subir_parte(
    carga_id: str,
    n: int,
    parte: ParteCargaIn,
    repo: BookRepository = Depends(get_repo),
) -> dict:
    """
    Recibe una parte del libro secuencialmente.
    Es idempotente: reenviar la misma parte sobreescribe sin duplicar.
    """
    if n < 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El número de parte debe ser mayor o igual a 1.",
        )

    carga = await repo.obtener_carga(carga_id)
    if not carga:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Sesión de carga '{carga_id}' no encontrada.",
        )

    ok = await repo.guardar_parte_carga(
        carga_id=carga_id,
        n=n,
        total=parte.total,
        texto=parte.texto,
    )
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error al persistir la parte en el servidor.",
        )

    carga_actualizada = await repo.obtener_carga(carga_id)
    partes_map = carga_actualizada.get("partes", {}) if carga_actualizada else {}

    return {
        "ok": True,
        "parte": n,
        "recibidas": len(partes_map),
        "total": parte.total,
    }


@router.get("/cargas/{carga_id}", response_model=EstadoCargaOut)
async def consultar_estado_carga(
    carga_id: str,
    repo: BookRepository = Depends(get_repo),
) -> EstadoCargaOut:
    """Devuelve las partes ya recibidas para permitir reanudar tras un corte."""
    carga = await repo.obtener_carga(carga_id)
    if not carga:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Sesión de carga '{carga_id}' no encontrada.",
        )

    partes_map = carga.get("partes", {})
    partes_recibidas = sorted(int(k) for k in partes_map.keys())

    return EstadoCargaOut(
        carga_id=carga_id,
        total_partes=carga.get("total_partes", 0),
        partes_recibidas=partes_recibidas,
    )


@router.post("/cargas/{carga_id}/finalizar")
async def finalizar_carga(
    carga_id: str,
    body: FinalizarCargaIn,
    repo: BookRepository = Depends(get_repo),
) -> dict:
    """
    Ensambla el texto, verifica el hash SHA-256, fragmenta e ingesta el libro.

    Criterios cubiertos:
    - B4a: Falta alguna parte → HTTP 400.
    - B4b: Hash SHA-256 no coincide → HTTP 400.
    - B4c: Hash ya pertenece a otro libro → HTTP 409 Conflict.
    - B4d: Éxito → fragmentos persistidos, hash guardado, carga eliminada.
    - B7:  Tagger resiliente — fallo no cancela la ingesta.
    """
    # 1. Obtener la sesión de carga
    carga = await repo.obtener_carga(carga_id)
    if not carga:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Sesión de carga '{carga_id}' no encontrada.",
        )

    # 2. Verificar que todas las partes de 1..total estén presentes (B4a)
    total = carga.get("total_partes", 0)
    partes: dict = carga.get("partes", {})
    # Las claves pueden ser str (Mongo) o int (Fake)
    partes_recibidas = {int(k) for k in partes.keys()}
    partes_esperadas = set(range(1, total + 1))
    partes_faltantes = partes_esperadas - partes_recibidas

    if partes_faltantes:
        faltantes_str = ", ".join(str(p) for p in sorted(partes_faltantes))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Faltan las partes: {faltantes_str} (de {total} en total).",
        )

    # 3. Ensamblar texto en orden correlativo
    texto_ensamblado = "".join(partes[k] for k in sorted(partes.keys(), key=int))

    # 4. Calcular hash SHA-256 del texto ensamblado (B4b)
    hash_calculado = hashlib.sha256(texto_ensamblado.encode("utf-8")).hexdigest()
    if hash_calculado != body.hash_sha256:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "El hash SHA-256 proporcionado no coincide con el del texto ensamblado. "
                "Verificá la integridad del transporte."
            ),
        )

    # 5. Verificar duplicados por hash (B4c / 409 Conflict)
    libro_duplicado = await repo.buscar_libro_por_hash(body.hash_sha256)
    if libro_duplicado:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Ya existe un libro con ese contenido: "
                f"'{libro_duplicado.titulo}' (slug: '{libro_duplicado.slug}'). "
                "El hash SHA-256 debe ser único en el corpus."
            ),
        )

    # 6. Obtener el libro asociado a esta carga
    slug = carga.get("slug", "")
    libro_id = carga.get("libro_id", "")
    libro = await repo.obtener_libro(slug)
    if not libro:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"No se encontró el libro asociado a la carga (slug: '{slug}').",
        )

    # 7. Fragmentar el texto ensamblado (B6)
    fragmentos = fragmentar_texto(
        texto=texto_ensamblado,
        libro_slug=slug,
        libro_id=libro_id,
    )

    # 8. Ejecutar tagueo seguro sobre cada fragmento (B7 — resiliente)
    import asyncio
    fragmentos_tageados = []
    for frag in fragmentos:
        frag_tageado = await ejecutar_tagueo_seguro(_tagger_activo, frag, libro)
        fragmentos_tageados.append(frag_tageado)

    # 9. Persistir fragmentos en el repositorio
    await repo.guardar_fragmentos(fragmentos_tageados)

    # 10. Actualizar el libro con su hash_texto y estado
    await repo.actualizar_libro(slug, {"hash_texto": body.hash_sha256})

    # 11. Eliminar la sesión de carga temporal
    await repo.eliminar_carga(carga_id)

    return {
        "ok": True,
        "libro_id": libro_id,
        "slug": slug,
        "fragmentos_creados": len(fragmentos_tageados),
    }
