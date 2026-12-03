"""Tres filtros de hechos: el prompt corto, los ejemplos de filter_es.json y la selección por ids."""

from __future__ import annotations

import difflib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILTER_ES = (
    ROOT.parent
    / "adaptacion-espanol"
    / "hipporag"
    / "src"
    / "hipporag"
    / "prompts"
    / "filter_es.json"
)

SISTEMA_ACTUAL = (
    "Filtra hechos según su relevancia para la pregunta. "
    "Selecciona como máximo 4 hechos de la lista. "
    'Si ninguno sirve, devuelve {"fact": []}. '
    "No inventes hechos. Responde solo JSON {\"fact\": [[sujeto, predicado, objeto], ...]}."
)

SISTEMA_IDS = (
    "Filtra hechos según su relevancia para la pregunta. "
    "Los candidatos están numerados. Devuelve como máximo 4 ids de esa lista. "
    'Si ninguno sirve, devuelve {"ids": []}. '
    'No inventes ids. Responde solo JSON {"ids": [0, 1]}.'
)


def clave_de(triple: list) -> str:
    return json.dumps([str(x).casefold().strip() for x in triple], ensure_ascii=False)


def _triples_validos(elegidos) -> list[list[str]]:
    filas = []
    if not isinstance(elegidos, list):
        return filas
    for tri in elegidos:
        if isinstance(tri, list) and len(tri) == 3:
            filas.append([str(x) for x in tri])
    return filas


def coincidencia_exacta(elegidos: list[list[str]], candidatos: list[dict]) -> list[dict]:
    por_clave = {clave_de(row["triple"]): row for row in candidatos}
    kept = []
    vistos = set()
    for tri in elegidos:
        row = por_clave.get(clave_de(tri))
        if row is None or row["fact_id"] in vistos:
            continue
        vistos.add(row["fact_id"])
        kept.append(row)
        if len(kept) == 4:
            break
    return kept


def coincidencia_cercana(elegidos: list[list[str]], candidatos: list[dict]) -> list[dict]:
    exactos = coincidencia_exacta(elegidos, candidatos)
    if exactos:
        return exactos
    opciones = [" | ".join(str(x) for x in row["triple"]) for row in candidatos]
    kept = []
    vistos = set()
    for tri in elegidos:
        pedido = " | ".join(tri)
        cerca = difflib.get_close_matches(pedido, opciones, n=1, cutoff=0.8)
        if not cerca:
            continue
        row = candidatos[opciones.index(cerca[0])]
        if row["fact_id"] in vistos:
            continue
        vistos.add(row["fact_id"])
        kept.append(row)
        if len(kept) == 4:
            break
    return kept


def por_ids(ids, candidatos: list[dict]) -> list[dict]:
    kept = []
    vistos = set()
    if not isinstance(ids, list):
        return kept
    for raw in ids:
        if isinstance(raw, bool) or not isinstance(raw, int):
            continue
        if raw < 0 or raw >= len(candidatos):
            continue
        row = candidatos[raw]
        if row["fact_id"] in vistos:
            continue
        vistos.add(row["fact_id"])
        kept.append(row)
        if len(kept) == 4:
            break
    return kept


def prompt_ejemplos(pregunta: str, candidatos: list[dict]) -> tuple[str, str]:
    prog = json.loads(FILTER_ES.read_text(encoding="utf-8"))["prog"]
    bloques = []
    for demo in prog["demos"]:
        bloques.append(
            "Pregunta:\n"
            + demo["question"]
            + "\nCandidatos:\n"
            + demo["fact_before_filter"]
            + "\nSelección:\n"
            + demo["fact_after_filter"]
        )
    usuario = (
        "\n\n".join(bloques)
        + "\n\nPregunta:\n"
        + pregunta
        + "\nCandidatos:\n"
        + json.dumps({"fact": [row["triple"] for row in candidatos]}, ensure_ascii=False)
        + '\nSelección:\nResponde solo JSON {"fact": [[sujeto, predicado, objeto], ...]}.'
    )
    return prog["system"], usuario


def prompt_de(variante: str, pregunta: str, candidatos: list[dict]) -> tuple[str, str]:
    hechos = {"fact": [row["triple"] for row in candidatos]}
    if variante == "actual":
        usuario = "Pregunta:\n" + pregunta + "\n\nCandidatos:\n" + json.dumps(hechos, ensure_ascii=False)
        return SISTEMA_ACTUAL, usuario
    if variante == "ejemplos":
        return prompt_ejemplos(pregunta, candidatos)
    if variante == "ids":
        lineas = [
            f"{i}. {json.dumps(row['triple'], ensure_ascii=False)}" for i, row in enumerate(candidatos)
        ]
        usuario = "Pregunta:\n" + pregunta + "\n\nCandidatos:\n" + "\n".join(lineas)
        return SISTEMA_IDS, usuario
    raise ValueError(variante)


def quedarse_con(variante: str, crudo: dict, candidatos: list[dict]) -> list[dict]:
    if variante == "ids":
        return por_ids(crudo.get("ids"), candidatos)
    elegidos = _triples_validos(crudo.get("fact"))
    if variante == "ejemplos":
        return coincidencia_cercana(elegidos, candidatos)
    if variante == "actual":
        return coincidencia_exacta(elegidos, candidatos)
    raise ValueError(variante)
