#!/usr/bin/env python3
"""Comprobación automática de TASK-02/03/04 sobre la copia local."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HIPPO = ROOT / "hipporag"
SRC = HIPPO / "src" / "hipporag"
errors: list[str] = []


def need(cond: bool, msg: str) -> None:
    if not cond:
        errors.append(msg)


def main() -> int:
    commit = (HIPPO / "COMMIT").read_text().strip()
    need(commit.startswith("d5c8329"), f"COMMIT inesperado: {commit}")

    hippo = (SRC / "HippoRAG.py").read_text()
    for name in [
        "def index(",
        "def rag_qa(",
        "def retrieve(",
        "def qa(",
        "def get_query_embeddings(",
        "def rerank_facts(",
        "def run_ppr(",
        "Wikipedia Title:",
        "split('Answer:')",
        "directed=False",
    ]:
        need(name in hippo, f"HippoRAG.py sin {name!r}")

    openie = (SRC / "information_extraction" / "openie_openai.py").read_text()
    need("def ner(" in openie, "openie sin ner")
    need("def triple_extraction(" in openie, "openie sin triple_extraction")
    need("def batch_openie(" in openie, "openie sin batch_openie")
    need('named_entities' in openie, "openie sin named_entities")

    ner = (SRC / "prompts" / "templates" / "ner.py").read_text()
    need("Your task is to extract named entities" in ner, "ner.py sin instrucción EN")
    need("Radio City" in ner, "ner.py sin ejemplo Radio City")
    need("${passage}" in ner, "ner.py sin ${passage}")

    triples = (SRC / "prompts" / "templates" / "triple_extraction.py").read_text()
    need("from .ner import one_shot_ner_paragraph" in triples, "triples no importa ejemplo de ner")
    need("RDF" in triples, "triples sin instrucción RDF")

    linking = (SRC / "prompts" / "linking.py").read_text()
    need("query_to_fact" in linking and "query_to_passage" in linking, "linking sin claves")

    rerank = (SRC / "rerank.py").read_text()
    need("[[ ## fact_after_filter ## ]]" in rerank, "rerank sin marcador fact_after_filter")
    need("difflib.get_close_matches" in rerank, "rerank sin difflib")

    need((SRC / "prompts" / "filter_default_prompt.py").exists(), "falta filter_default_prompt.py")
    need((SRC / "prompts" / "templates" / "rag_qa_musique.py").exists(), "falta rag_qa_musique.py")

    # text_processing unicode
    misc = (SRC / "utils" / "misc_utils.py").read_text()
    m = re.search(r"def text_processing\(text\):(.*?)(?=\ndef )", misc, re.S)
    need(m is not None, "no hallé text_processing")
    ns: dict = {}
    exec(m.group(0), ns)  # noqa: S102 — solo la función del archivo local
    out = ns["text_processing"]("Ñandú en Bogotá")
    need(out == "ñandú en bogotá", f"text_processing falló: {out!r}")

    # entregables de las tres tareas
    for name in ["reconocimiento-flujo.md", "partes-idioma.md", "contraste-adaptacion.md"]:
        path = Path(__file__).resolve().parent / name
        need(path.is_file() and path.stat().st_size > 100, f"faltá entregable {name}")

    contraste = (Path(__file__).resolve().parent / "contraste-adaptacion.md").read_text(encoding="utf-8")
    need("**Cuadra**" in contraste, "contraste sin veredictos Cuadra")
    need("ner.py" in contraste and "HippoRAG.py" in contraste, "contraste incompleto")

    if errors:
        print("FALLÓ:")
        for e in errors:
            print(" -", e)
        return 1
    print("OK — commit, flujo, partes en inglés y contraste verificados sobre la copia local.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
