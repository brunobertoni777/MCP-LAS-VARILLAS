"""
tests/test_carga_modelos.py
───────────────────────────
T4 (Parte 02) — Pruebas unitarias para modelos Pydantic de transporte de cargas.
Cubre los Criterios B2, B3, B4 y B5:
- ParteCargaIn: total (entero >= 1), texto (string no vacío, valida límite MAX_PARTE_CHARS).
- EstadoCargaOut: carga_id, total_partes, partes_recibidas (lista ordenada de enteros).
- FinalizarCargaIn: hash_sha256 (cadena hexadecimal de 64 caracteres).
- IniciarCargaOut: libro_id, slug, carga_id.
"""
import pytest
from pydantic import ValidationError
from config import settings
from models.carga import ParteCargaIn, EstadoCargaOut, FinalizarCargaIn, IniciarCargaOut


def test_parte_carga_in_valida():
    """ParteCargaIn acepta total >= 1 y texto válido dentro de los límites."""
    parte = ParteCargaIn(total=4, texto="Contenido válido de la parte 1.")
    assert parte.total == 4
    assert parte.texto == "Contenido válido de la parte 1."


def test_parte_carga_in_total_menor_a_1_invalido():
    """total=0 o total negativo debe fallar con ValidationError."""
    with pytest.raises(ValidationError):
        ParteCargaIn(total=0, texto="Texto de prueba")

    with pytest.raises(ValidationError):
        ParteCargaIn(total=-2, texto="Texto de prueba")


def test_parte_carga_in_texto_vacio_invalido():
    """texto vacío debe fallar con ValidationError (min_length=1)."""
    with pytest.raises(ValidationError):
        ParteCargaIn(total=1, texto="")


def test_parte_carga_in_supera_limite_max_parte_chars():
    """Si el texto supera settings.MAX_PARTE_CHARS, debe fallar la validación."""
    texto_largo = "x" * (settings.MAX_PARTE_CHARS + 1)
    with pytest.raises(ValidationError) as exc_info:
        ParteCargaIn(total=1, texto=texto_largo)
    assert any("texto" in str(e["loc"]) for e in exc_info.value.errors())


def test_estado_carga_out_valido():
    """EstadoCargaOut devuelve carga_id, total_partes y partes_recibidas (lista ordenada)."""
    estado = EstadoCargaOut(
        carga_id="carga_12345",
        total_partes=5,
        partes_recibidas=[1, 2, 3],
    )
    assert estado.carga_id == "carga_12345"
    assert estado.total_partes == 5
    assert estado.partes_recibidas == [1, 2, 3]


def test_finalizar_carga_in_hash_valido():
    """FinalizarCargaIn valida un hash SHA-256 en formato hexadecimal de 64 caracteres."""
    hash_sha256 = "a591a6d40bf420404a011733cfb7b190d62c65bf0bcda32b57b277d9ad9f146e"
    payload = FinalizarCargaIn(hash_sha256=hash_sha256)
    assert payload.hash_sha256 == hash_sha256


def test_finalizar_carga_in_hash_invalido_longitud():
    """Un hash con longitud menor o mayor a 64 caracteres falla."""
    with pytest.raises(ValidationError):
        FinalizarCargaIn(hash_sha256="abc123")


def test_finalizar_carga_in_hash_invalido_no_hex():
    """Un hash que contenga caracteres no hexadecimales falla."""
    hash_invalido = "g" * 64
    with pytest.raises(ValidationError):
        FinalizarCargaIn(hash_sha256=hash_invalido)


def test_iniciar_carga_out_valido():
    """IniciarCargaOut contiene libro_id, slug y carga_id."""
    inicio = IniciarCargaOut(
        libro_id="id_mongo_abc",
        slug="libro-origen",
        carga_id="carga_xyz",
    )
    assert inicio.libro_id == "id_mongo_abc"
    assert inicio.slug == "libro-origen"
    assert inicio.carga_id == "carga_xyz"
