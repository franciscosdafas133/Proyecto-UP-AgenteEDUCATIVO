"""Entrada de la versión nueva: usa(data) decide si atiende el turno y fluir(data) emite el trozo y el fin.

Contrato con la página en PLAN/2-CONTRATOS.md. Por ahora (tarea 01) responde una frase fija para probar la conexión.
"""
from __future__ import annotations

import time

import config
import quiz
from tutor import traza

FRASE = "Versión nueva conectada."
FRASE_ARCHIVO = "Versión nueva conectada. Esta versión todavía no lee archivos."
VACIA = {"version": 1, "abierto": None, "pausa": [], "antes": None, "explicado": [], "retos_vistos": []}


def usa(data: dict) -> bool:
    """Verdadero con PLUMA_FLUJO=tutor, también con archivos. Un quiz de chat en curso sigue por el camino de siempre."""
    if config.FLUJO != "tutor":
        return False
    if "prueba" in data:
        quiz.fijar_estado(data.get("prueba"))
    return not quiz.en_curso()


def _trae_archivo(data: dict) -> bool:
    return bool(data.get("adjunto"))


def _mesa(prueba: dict) -> dict:
    """La mesa guardada, o una vacía si falta, es vieja o está rota. La tarea 04 la reemplaza por mesa.py."""
    mesa = prueba.get("tutor")
    if isinstance(mesa, dict) and mesa.get("version") == VACIA["version"]:
        return mesa
    return {**VACIA, "pausa": [], "explicado": [], "retos_vistos": []}


def fluir(data: dict):
    inicio, anotar = time.perf_counter(), traza.Turno(data.get("messages") or [])
    prueba = data.get("prueba") if isinstance(data.get("prueba"), dict) else {}
    texto = (FRASE_ARCHIVO if _trae_archivo(data) else FRASE) + "\n\nFuente: ninguna."
    yield {"tipo": "trozo", "texto": texto}
    anotar.cerrar(texto)
    yield {"tipo": "fin", "estado": "ok", "texto": texto, "pasajes": [],
           "latencia_ms": int((time.perf_counter() - inicio) * 1000), "politica": "conversar",
           "traza_pasajes": {"recuperados": [], "enviados": [], "citados": []},
           "prueba": {**prueba, "tutor": _mesa(prueba)}}
