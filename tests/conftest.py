# tests/conftest.py
# ─────────────────
# Se ejecuta ANTES de que pytest importe cualquier módulo de la aplicación.
# Establece variables de entorno mínimas con setdefault (nunca sobreescribe
# las del desarrollador) para que config.py pueda crear settings = Settings()
# en el nivel de módulo sin lanzar ValidationError.
#
# IMPORTANTE: estos valores son solo para tests. No son credenciales reales.

import os

os.environ.setdefault("MONGODB_URL", "mongodb://localhost:27017")
os.environ.setdefault("MONGODB_DB", "lasvarillas_test")
os.environ.setdefault("ADMIN_KEY", "clave_de_test_no_usar_en_produccion")
