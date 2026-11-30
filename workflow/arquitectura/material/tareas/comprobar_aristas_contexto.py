#!/usr/bin/env python3
"""Nodos de pasaje y aristas de contexto. Sin sinonimia."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATH = ROOT / "extraido" / "aristas-contexto.json"
OPENIE = ROOT / "extraido" / "openie-corpus.json"


def main() -> None:
    graph = json.loads(PATH.read_text(encoding="utf-8"))
    openie = json.loads(OPENIE.read_text(encoding="utf-8"))
    assert graph["paso_paper"] == "contexto"
    nodes = {n["id"]: n for n in graph["nodes"]}
    passages = {n["id"] for n in graph["nodes"] if n["kind"] == "passage"}
    assert passages == {item["id"] for item in openie["items"]}
    assert all(e["kind"] == "context" for e in graph["edges"])
    for edge in graph["edges"]:
        assert nodes[edge["source"]]["kind"] == "passage"
        assert nodes[edge["target"]]["kind"] == "entity"
        assert edge["passage_id"] == edge["source"]
    print(f"contexto: {len(passages)} pasajes, {len(graph['edges'])} aristas")


if __name__ == "__main__":
    main()
