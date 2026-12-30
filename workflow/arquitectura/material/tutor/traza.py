"""Qué pasó en cada turno de la versión nueva, solo en local y solo con TUTOR_TRAZA=1.

Una línea JSON por turno en la carpeta temporal del sistema (fuera de git); se conservan los últimos 200. Si no se
puede escribir, el turno sigue igual. Para verla, desde workflow/arquitectura/material:

    python3 -m tutor.traza          # el último turno
    python3 -m tutor.traza --todo   # la última conversación
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import sys
import tempfile
import threading
import time
from pathlib import Path

import proveedor_openai as PO

ARCHIVO = Path(tempfile.gettempdir()) / "eduka-tutor-traza.jsonl"
MAXIMO = 200
_CLAVE = re.compile(r"sk-[A-Za-z0-9_\-]{8,}")
_CANDADO = threading.Lock()   # el servidor atiende cada pedido en su hilo


def activa() -> bool:
    return os.environ.get("TUTOR_TRAZA") == "1"


def _huella(messages: list[dict]) -> str:
    return hashlib.sha256(json.dumps(messages, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


class Turno:
    """Un turno: la huella de su conversación y la del turno anterior (la misma sin las dos últimas entradas) las
    encadenan, así dos charlas que empiezan igual no se mezclan. Regenerar deja la misma huella."""

    def __init__(self, messages):
        self.inicio, self.uso0 = time.perf_counter(), len(PO.USO)
        messages = [m for m in messages if isinstance(m, dict)] if isinstance(messages, list) else []
        ultimo = next((m for m in reversed(messages) if m.get("role") == "user"), {})
        self.dato = {"huella": _huella(messages), "previa": _huella(messages[:-2]) if len(messages) > 2 else "",
                     "mensaje": str(ultimo.get("content") or ""), "pasos": []}

    def paso(self, herramienta: str, pide, devuelve) -> None:
        self.dato["pasos"].append({"herramienta": herramienta, "pide": pide, "devuelve": devuelve})

    def cerrar(self, respuesta: str) -> None:
        if not activa():
            return
        self.dato.update({"hora": time.strftime("%H:%M:%S"), "respuesta": respuesta,
                          "segundos": round(time.perf_counter() - self.inicio, 2), "uso": PO.USO[self.uso0:]})
        try:
            linea = _CLAVE.sub("[clave]", json.dumps(self.dato, ensure_ascii=False))
            with _CANDADO:
                previas = ARCHIVO.read_text(encoding="utf-8").splitlines() if ARCHIVO.exists() else []
                # Solo la lee su dueño: guarda mensajes de alumnos.
                fd = os.open(ARCHIVO, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    f.write("\n".join([*previas, linea][-MAXIMO:]) + "\n")
                os.chmod(ARCHIVO, 0o600)
        except (OSError, TypeError, ValueError):
            pass


def _precios() -> dict:
    """La tabla PRECIO de medir_flujo.py, leída sin importarlo (importa motores viejos)."""
    arbol = ast.parse((Path(__file__).resolve().parents[1] / "medir_flujo.py").read_text(encoding="utf-8"))
    for nodo in arbol.body:
        if isinstance(nodo, ast.Assign) and any(getattr(t, "id", "") == "PRECIO" for t in nodo.targets):
            return ast.literal_eval(nodo.value)
    return {}


def costo(uso: list[dict], precios: dict) -> float | None:
    total = 0.0
    for u in uso:
        precio = next((v for k, v in precios.items() if u["modelo"].startswith(k)), None)
        if precio is None:
            return None
        total += ((u["entrada"] - u["cache"]) * precio[0] + u["cache"] * precio[1] + u["salida"] * precio[2]) / 1e6
    return total


def _corto(valor, largo: int = 300) -> str:
    texto = valor if isinstance(valor, str) else json.dumps(valor, ensure_ascii=False)
    return texto if len(texto) <= largo else texto[:largo] + "…"


def mostrar(dato: dict, precios: dict) -> str:
    gasto = costo(dato.get("uso") or [], precios)
    lineas = [f"[{dato.get('hora', '')}] {dato.get('segundos', 0)} s · "
              + (f"{gasto:.5f} USD" if gasto is not None else "costo: modelo sin precio")
              + f" · {len(dato.get('uso') or [])} llamadas",
              f"  Alumno: {_corto(dato.get('mensaje', ''))}"]
    for p in dato.get("pasos") or []:
        lineas.append(f"  → {p['herramienta']} {_corto(p['pide'], 200)}")
        lineas.append(f"    ← {_corto(p['devuelve'])}")
    lineas.append(f"  EDÜKA: {_corto(dato.get('respuesta', ''), 600)}")
    return "\n".join(lineas)


def _leer() -> list[dict]:
    filas = []
    for linea in ARCHIVO.read_text(encoding="utf-8").splitlines() if ARCHIVO.exists() else []:
        try:
            filas.append(json.loads(linea))
        except ValueError:
            continue        # una línea cortada no tapa las demás
    return [f for f in filas if isinstance(f, dict)]


def conversacion(filas: list[dict]) -> list[dict]:
    """La conversación del último turno: se sigue la cadena de huellas hacia atrás."""
    cadena = [filas[-1]]
    for fila in reversed(filas[:-1]):
        if cadena[0].get("previa") and fila.get("huella") == cadena[0]["previa"]:
            cadena.insert(0, fila)
    return cadena


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    filas = _leer()
    if not filas:
        print(f"No hay turnos en {ARCHIVO}. ¿Corriste la página con PLUMA_FLUJO=tutor?")
        return
    filas = conversacion(filas) if "--todo" in argv else filas[-1:]
    precios = _precios()
    print("\n\n".join(mostrar(f, precios) for f in filas))


if __name__ == "__main__":
    main()
