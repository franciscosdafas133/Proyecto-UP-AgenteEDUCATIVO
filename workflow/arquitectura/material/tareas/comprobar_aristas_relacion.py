#!/usr/bin/env python3
"""Nodos de frase y aristas de relación, todavía sin pasajes ni sinonimia."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATH = ROOT / "extraido" / "aristas-relacion.json"
OPENIE = ROOT / "extraido" / "openie-corpus.json"


def main() -> None:
    graph = json.loads(PATH.read_text(encoding="utf-8"))
    openie = json.loads(OPENIE.read_text(encoding="utf-8"))
    assert graph["paso_paper"] == "relacion"
    nodes = {n["id"]: n for n in graph["nodes"]}
    assert nodes and all(n["kind"] == "entity" for n in nodes.values())
    assert all(e["kind"] == "relation" for e in graph["edges"])
    for edge in graph["edges"]:
        assert edge["source"] in nodes and edge["target"] in nodes
        assert edge["predicate"].strip()
        assert edge["passage_id"]
    expected = 0
    for item in openie["items"]:
        if item["ok"]:
            expected += len(item["triples"])
    assert len(graph["edges"]) == expected
    print(f"relacion: {len(nodes)} frases, {len(graph['edges'])} aristas")


if __name__ == "__main__":
    main()
