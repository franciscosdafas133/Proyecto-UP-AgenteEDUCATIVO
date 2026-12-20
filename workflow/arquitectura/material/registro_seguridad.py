"""Registro de eventos de seguridad: una línea JSON por evento en stderr, sin texto del estudiante."""

import json
import sys
import time


def registrar(tipo: str, **datos) -> None:
    linea = {"seguridad": tipo, "ts": round(time.time(), 3), **datos}
    try:
        sys.stderr.write(json.dumps(linea, ensure_ascii=False, default=str) + "\n")
    except (OSError, ValueError):  # el registro nunca tumba la respuesta
        pass
