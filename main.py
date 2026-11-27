"""
main.py
───────
Aplicación FastAPI principal — Taller MCP 3: Biblioteca Multi-libro · Las Varillas Digital.

Mantiene los endpoints heredados del Taller 2.2:
  - GET  /api/fundacion  (FundacionRepository en JSON)
  - WS   /ws/chat        (Agente MCP con Ollama)
  - GET  /               (index.html estático)

Agrega (Parte 02):
  - /api/admin/*  (admin_router — requiere X-Admin-Key, Criterio B8)
  - CORSMiddleware leyendo CORS_ORIGINS desde config.py
  - Lifespan que construye MongoBookRepository e inyecta ManualTagger,
    cierra conexiones al apagar y falla con mensaje claro si MONGODB_URL
    es inválida (sin exponer la contraseña).
"""
import os
import json
import logging
import re
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import requests
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from config import settings
from db import get_db_async, cerrar_conexiones
from llm import OllamaClient
from mcp_client import MCPManager
from agent import Agent
from repository import FundacionRepository
from repositories.mongo import MongoBookRepository
from services.tagger import ManualTagger
from routers.admin import router as admin_router
from routers.publico import router as publico_router
from routers.deps import get_repo

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("mcp-backend")


def _sanitizar_mensaje(mensaje: str, url_completa: str) -> str:
    """
    Reemplaza en `mensaje` tanto la URL completa como la contraseña
    (en su forma literal, decodificada y codificada) por '***'.
    Nunca expone secretos en logs (Criterio A5).

    Casos cubiertos:
    - Contraseña vacía → no hace replace de "" (mensaje queda intacto).
    - Contraseña URL-encoded (ej: pass%40word) → sanitiza la forma literal,
      la decodificada (urllib.parse.unquote) y la re-codificada (quote).
    """
    from urllib.parse import unquote, quote

    # 1. Reemplazar la URL completa si aparece literalmente en el mensaje
    resultado = mensaje.replace(url_completa, "mongodb://***@***")

    # 2. Extraer la contraseña literal de la URL: mongodb://user:PASS@host
    m = re.search(r"://[^:]+:([^@]+)@", url_completa)
    if not m:
        return resultado  # Sin contraseña (ej: mongodb://host) — no hay nada que sanitizar

    contrasena_literal = m.group(1)
    if not contrasena_literal:
        return resultado  # Contraseña vacía — no reemplazar "" para no corromper el mensaje

    # 3. Calcular las tres variantes y reemplazar todas
    contrasena_decoded = unquote(contrasena_literal)
    contrasena_encoded = quote(contrasena_decoded, safe="")

    for variante in {contrasena_literal, contrasena_decoded, contrasena_encoded}:
        if variante:  # protección extra ante strings vacíos
            resultado = resultado.replace(variante, "***")

    return resultado

# ── Constantes heredadas del Taller 2.2 ───────────────────────────────────────
_BASE = os.path.dirname(__file__)
SERVER_SCRIPT = os.path.join(_BASE, "server.py")
INDEX_FILE = os.path.join(_BASE, "index.html")
ASSETS_DIR = os.path.join(_BASE, "assets")

mcp_manager = MCPManager(SERVER_SCRIPT)
llm_client = OllamaClient(settings.OLLAMA_URL, settings.OLLAMA_MODEL)
agent = Agent(llm=llm_client, mcp_manager=mcp_manager)
fundacion_repo = FundacionRepository()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    # ── Arranque: MCP (heredado) ───────────────────────────────────────────
    await mcp_manager.connect()

    # ── Arranque: MongoDB + inyección del repositorio admin ────────────────
    try:
        db = get_db_async()
        repo = MongoBookRepository(db)
        await repo.inicializar()
    except Exception as exc:
        # Sanitizamos la URL y el texto de la excepción antes de log y mensaje.
        url_bruta = settings.MONGODB_URL.get_secret_value()
        url_limpia = re.sub(r":[^@/]+@", ":***@", url_bruta)
        detalle_sanitizado = _sanitizar_mensaje(str(exc), url_bruta)
        logger.error(
            "Error al conectar con MongoDB [%s]: %s",
            type(exc).__name__,
            detalle_sanitizado,
        )
        raise RuntimeError(
            f"No se pudo conectar a MongoDB. "
            f"Revisa la variable MONGODB_URL (valor sanitizado: {url_limpia})."
        ) from None

    # Inyectar el repositorio real y el tagger en el router admin
    app.dependency_overrides.setdefault(get_repo, lambda: repo)

    yield

    # ── Apagado ───────────────────────────────────────────────────────────
    await mcp_manager.disconnect()
    await cerrar_conexiones()


app = FastAPI(
    title="Las Varillas Digital — API",
    lifespan=lifespan,
)

# ── CORSMiddleware (Criterio B8 / Parte 02) ───────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(admin_router)
app.include_router(publico_router)

# ── Endpoints heredados ───────────────────────────────────────────────────────
@app.get("/")
async def read_index():
    if not os.path.exists(INDEX_FILE):
        raise HTTPException(status_code=404, detail="index.html no encontrado.")
    return FileResponse(INDEX_FILE, media_type="text/html")


@app.get("/api/fundacion")
def get_fundacion():
    try:
        data = fundacion_repo.get_all()
        if not data:
            raise HTTPException(status_code=404, detail="Archivo de datos no encontrado o vacío.")
        full_text = fundacion_repo.get_full_text()
        return {"raw": data, "full_text": full_text}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al leer los datos: {str(e)}")


@app.websocket("/ws/chat")
async def websocket_endpoint(websocket: WebSocket):
    origin = websocket.headers.get("origin")
    if origin is not None and origin not in settings.CORS_ORIGINS:
        logger.warning(f"WebSocket rechazado, origen no permitido: {origin}")
        await websocket.close(code=1008)
        return

    await websocket.accept()
    logger.info("WebSocket: cliente conectado")
    messages = [mcp_manager.system_prompt]

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                user_text = str(json.loads(raw)["text"]).strip()
                if not user_text:
                    continue
                if len(user_text) > settings.MAX_MSG_CHARS:
                    await websocket.send_json({
                        "type": "error",
                        "message": f"El mensaje supera los {settings.MAX_MSG_CHARS} caracteres.",
                    })
                    continue
                await agent.responder(messages, user_text, notify=websocket.send_json)
                agent.recortar_historial(messages)
            except WebSocketDisconnect:
                raise
            except (json.JSONDecodeError, KeyError, TypeError):
                await websocket.send_json({"type": "error", "message": "Mensaje inválido."})
            except requests.RequestException as e:
                logger.error(f"Ollama no respondió: {e}")
                await websocket.send_json({
                    "type": "error",
                    "message": "No se pudo contactar al modelo (¿Ollama está corriendo?).",
                })
            except Exception as e:
                logger.exception(f"Error procesando mensaje: {e}")
                await websocket.send_json({"type": "error", "message": "Ocurrió un error interno."})
    except WebSocketDisconnect:
        logger.info("WebSocket: cliente desconectado")


if os.path.isdir(ASSETS_DIR):
    app.mount("/assets", StaticFiles(directory=ASSETS_DIR), name="assets")
else:
    logger.warning(f"No existe la carpeta de assets: {ASSETS_DIR}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.HOST, port=settings.PORT)
