"""Qué trae el índice de búsqueda que está en la máquina, para las pruebas que dependen de él.

Desde el 18/12/2026 el índice de producción es de OpenAI (text-embedding-3-large, 3072 dimensiones) y solo
trae vectores de pasajes: el chat busca por pasajes (DPR). El modo grafo de HippoRAG (entidades, hechos, PPR)
y los vectores de pregunta guardados son del índice de Gemini (768). Las pruebas de esas piezas se saltan,
con aviso, solo cuando el índice no las tiene; con el índice de Gemini corren igual que antes.
"""
from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path

EXTRAIDO = Path(__file__).resolve().parent.parent / "extraido"


@lru_cache(maxsize=1)
def _resumen() -> dict:
    datos = json.loads((EXTRAIDO / "embeddings.json").read_text(encoding="utf-8"))
    pasaje = next(iter(datos.get("passage", {}).values()), [])
    return {"entidades": len(datos.get("entity") or {}), "hechos": len(datos.get("fact") or {}), "dimension": len(pasaje)}


def saltar_sin_grafo(prueba: str) -> None:
    """Termina la prueba (sin falla) si el índice no tiene vectores de entidades ni de hechos."""
    r = _resumen()
    if not r["entidades"] and not r["hechos"]:
        print(f"{prueba}: SALTA — el índice actual ({r['dimension']} dims) solo trae pasajes; el modo grafo no tiene vectores")
        sys.exit(0)


def saltar_si_dimension(prueba: str, dimension: int) -> None:
    """Termina la prueba (sin falla) si los vectores guardados que usa no son de la dimensión del índice."""
    r = _resumen()
    if dimension != r["dimension"]:
        print(f"{prueba}: SALTA — sus vectores guardados son de {dimension} dims y el índice actual de {r['dimension']}")
        sys.exit(0)
