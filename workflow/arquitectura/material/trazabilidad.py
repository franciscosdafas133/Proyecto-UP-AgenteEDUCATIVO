"""Identidad de los pasajes y el nombre que el manual usa para el punto."""

from __future__ import annotations

import json
import re
from pathlib import Path

from pedagogia import marcadores_pasaje

_PUNTO_MANUAL = re.compile(r"punto y seguido|punto y aparte", re.I)
_PUNTO_FINAL = re.compile(r"\bpunto final\b", re.I)


def pide_punto_final(texto: str) -> bool:
    return bool(_PUNTO_FINAL.search(texto or ""))


def consulta_busqueda(texto: str) -> str:
    """«Punto final» no está en el manual: la búsqueda también pide sus nombres."""

    if pide_punto_final(texto) and not _PUNTO_MANUAL.search(texto or ""):
        return f"{texto}\nEn el manual: punto y seguido y punto y aparte."
    return texto


def es_punto_del_manual(pasaje: dict) -> bool:
    return bool(_PUNTO_MANUAL.search(f"{pasaje.get('title', '')} {pasaje.get('text', '')}"))


def pasajes_de_punto(pasajes: list[dict]) -> list[dict]:
    return [pasaje for pasaje in pasajes if es_punto_del_manual(pasaje)]


AVISO_PUNTO = (
    "El alumno dijo «punto final». En el manual ese signo es el punto y seguido "
    "o el punto y aparte: relaciónalos, cita el pasaje con [P#] y no escribas [SIN_SOPORTE]."
)

RELATO_PUNTO = (
    "En el manual no aparece «punto final»: el punto y seguido separa oraciones dentro de un párrafo "
    "y el punto y aparte separa párrafos. ¿Cuál de los dos corresponde a tu enunciado?"
)


def ficha(pasaje: dict) -> dict:
    return {
        "passage_id": str(pasaje.get("passage_id") or ""),
        "page": int(pasaje.get("page") or 0),
        "title": str(pasaje.get("title") or ""),
    }


def citados_por_marca(crudo: str, usados: list[dict]) -> list[dict]:
    return [usados[n - 1] for n in sorted(marcadores_pasaje(crudo or "")) if 1 <= n <= len(usados)]


def version_archivo(manifiesto: Path, respaldo: str) -> str:
    """Versión declarada del índice. No recalcula el hash del embeddings."""

    try:
        datos = json.loads(manifiesto.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return respaldo
    for item in datos.get("archivos") or []:
        if item.get("ruta") == "embeddings.json" and item.get("sha256"):
            return "sha256:" + str(item["sha256"])
    return str(datos.get("version") or respaldo)
