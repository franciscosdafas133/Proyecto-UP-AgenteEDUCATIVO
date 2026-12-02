#!/usr/bin/env python3
"""Grafo de hechos: nodos de frase y de pasaje, aristas de relación y de contexto. Sin sinonimia."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GRAFO = ROOT / "extraido" / "grafo-hechos.json"
OPENIE = ROOT / "extraido" / "openie-corpus.json"


def main() -> None:
    graph = json.loads(GRAFO.read_text(encoding="utf-8"))
    openie = json.loads(OPENIE.read_text(encoding="utf-8"))
    assert graph["incluye_sinonimia"] is False
    assert graph["incluye_embeddings"] is False
    nodes = {n["id"]: n for n in graph["nodes"]}
    kinds = {n["kind"] for n in graph["nodes"]}
    assert kinds <= {"passage", "entity"}
    assert "passage" in kinds and "entity" in kinds
    edge_kinds = {e["kind"] for e in graph["edges"]}
    assert "synonymy" not in edge_kinds
    assert edge_kinds <= {"relation", "context"}
    assert "relation" in edge_kinds and "context" in edge_kinds
    for edge in graph["edges"]:
        assert edge["source"] in nodes and edge["target"] in nodes
        assert edge["passage_id"] in nodes
        assert nodes[edge["passage_id"]]["kind"] == "passage"
    passage_ids = {n["id"] for n in graph["nodes"] if n["kind"] == "passage"}
    openie_ids = {item["id"] for item in openie["items"]}
    assert passage_ids == openie_ids
    print(
        f"grafo nodos={len(nodes)} aristas={len(graph['edges'])} "
        f"sin sinonimia ni embeddings"
    )


if __name__ == "__main__":
    main()
