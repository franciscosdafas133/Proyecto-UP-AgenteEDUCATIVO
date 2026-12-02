#!/usr/bin/env python3
"""Invariantes del método. Debe salir 0 tras cada tarea de adaptación AD-2."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HIPPO = ROOT / "hipporag"
SRC = HIPPO / "src" / "hipporag"
ORIGINAL = ROOT.parent / "codigo" / "hipporag" / "src" / "hipporag"
errors: list[str] = []


def need(cond: bool, msg: str) -> None:
    if not cond:
        errors.append(msg)


def main() -> int:
    commit = (HIPPO / "COMMIT").read_text().strip()
    need(commit.startswith("d5c8329"), f"COMMIT inesperado: {commit}")

    hippo = (SRC / "HippoRAG.py").read_text()
    need("def index(" in hippo, "falta index")
    need("def rag_qa(" in hippo, "falta rag_qa")
    need("def run_ppr(" in hippo, "falta run_ppr")
    need("directed=False" in hippo, "run_ppr debe fijar directed=False")
    need("qa_top_k" in hippo, "falta qa_top_k")

    # Etiqueta de cierre de QA: Answer: (inglés) o Respuesta: (español)
    need(
        "split('Answer:')" in hippo or "split('Respuesta:')" in hippo,
        "HippoRAG.qa debe partir por Answer: o Respuesta:",
    )
    if "split('Respuesta:')" in hippo:
        need("Respuesta:" in hippo, "si el split es Respuesta:, también debe escribirse en el prompt")
        need("Pregunta:" in hippo and "Pensamiento:" in hippo, "faltan etiquetas Pregunta:/Pensamiento:")
    else:
        need("Wikipedia Title:" in hippo, "faltan etiquetas EN de QA")
        need("Question:" in hippo and "Thought:" in hippo, "faltan Question:/Thought:")

    ner = (SRC / "prompts" / "templates" / "ner.py").read_text()
    need("named_entities" in ner, "ner.py debe conservar named_entities")
    need("${passage}" in ner, "ner.py debe conservar ${passage}")

    triples = (SRC / "prompts" / "templates" / "triple_extraction.py").read_text()
    need("from .ner import one_shot_ner_paragraph" in triples, "triples debe importar el ejemplo de ner")
    need("{passage}" in triples and "{named_entity_json}" in triples, "triples debe conservar huecos")

    openie = (SRC / "information_extraction" / "openie_openai.py").read_text()
    need('named_entities' in openie, "openie_openai parser named_entities")
    if ORIGINAL.is_dir():
        orig_openie = (ORIGINAL / "information_extraction" / "openie_openai.py").read_text()
        need(openie == orig_openie, "openie_openai.py no se debe editar")

    linking = (SRC / "prompts" / "linking.py").read_text()
    need("'query_to_fact'" in linking and "'query_to_passage'" in linking, "claves linking")

    nv = (SRC / "embedding_model" / "NVEmbedV2.py").read_text()
    need("Instruct:" in nv and "Query:" in nv, "molde Instruct/Query")
    if ORIGINAL.is_dir():
        need(nv == (ORIGINAL / "embedding_model" / "NVEmbedV2.py").read_text(), "NVEmbedV2.py no se debe editar")

    rerank = (SRC / "rerank.py").read_text()
    need("[[ ## question ## ]]" in rerank, "marcador question")
    need("[[ ## fact_before_filter ## ]]" in rerank, "marcador fact_before_filter")
    need("[[ ## fact_after_filter ## ]]" in rerank, "marcador fact_after_filter")
    need("[[ ## completed ## ]]" in rerank, "marcador completed")
    need("difflib.get_close_matches" in rerank, "difflib")
    if ORIGINAL.is_dir():
        need(rerank == (ORIGINAL / "rerank.py").read_text(), "rerank.py no se debe editar")

    misc = (SRC / "utils" / "misc_utils.py").read_text()
    m = re.search(r"def text_processing\(text\):(.*?)(?=\ndef )", misc, re.S)
    need(m is not None, "text_processing")
    ns: dict = {}
    exec(m.group(0), ns)  # noqa: S102
    out = ns["text_processing"]("Ñandú en Bogotá")
    need(out == "ñandú en bogotá", f"text_processing: {out!r}")
    if ORIGINAL.is_dir():
        need(misc == (ORIGINAL / "utils" / "misc_utils.py").read_text(), "misc_utils no se debe editar")

    # Archivos de método que no deben diferir del original
    if ORIGINAL.is_dir():
        for rel in [
            "HippoRAG.py",  # puede diferir solo en etiquetas QA; se valida abajo por funciones críticas
        ]:
            pass
        for rel in [
            "information_extraction/openie_openai.py",
            "embedding_model/NVEmbedV2.py",
            "rerank.py",
            "utils/misc_utils.py",
        ]:
            a = (SRC / rel).read_text()
            b = (ORIGINAL / rel).read_text()
            need(a == b, f"{rel} difiere del original")

        # HippoRAG: run_ppr y pesos deben coincidir; se permite cambiar etiquetas de qa
        orig_hippo = (ORIGINAL / "HippoRAG.py").read_text()
        for snippet_name, pattern in [
            ("run_ppr_directed", r"directed=False"),
            ("add_fact_edges_def", r"def add_fact_edges\("),
            ("add_passage_edges_def", r"def add_passage_edges\("),
            ("add_synonymy_edges_def", r"def add_synonymy_edges\("),
            ("graph_search_def", r"def graph_search_with_fact_entities\("),
        ]:
            need(re.search(pattern, hippo) is not None, f"falta {snippet_name}")
            need(
                (re.search(pattern, hippo) is not None) == (re.search(pattern, orig_hippo) is not None),
                f"desalineado {snippet_name}",
            )

    if errors:
        print("FALLÓ invariantes:")
        for e in errors:
            print(" -", e)
        return 1
    print("OK — invariantes del método intactos en adaptacion-espanol/hipporag")
    return 0


if __name__ == "__main__":
    sys.exit(main())
