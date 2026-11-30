#!/usr/bin/env python3
"""Junta relación, contexto y sinonimia en el grafo de la indexación."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REL = ROOT / "extraido" / "aristas-relacion.json"
CTX = ROOT / "extraido" / "aristas-contexto.json"
SYN = ROOT / "extraido" / "aristas-sinonimia.json"
EMB = ROOT / "extraido" / "embeddings.json"
OUT = ROOT / "extraido" / "grafo-completo.json"


def main() -> None:
    relation = json.loads(REL.read_text(encoding="utf-8"))
    context = json.loads(CTX.read_text(encoding="utf-8"))
    synonymy = json.loads(SYN.read_text(encoding="utf-8"))
    model = json.loads(EMB.read_text(encoding="utf-8"))["model"]
    nodes = {node["id"]: node for node in context["nodes"]}
    edges = []
    edges.extend(relation["edges"])
    edges.extend(context["edges"])
    edges.extend(
        {
            "kind": "synonymy",
            "source": edge["source"],
            "target": edge["target"],
            "score": edge["score"],
        }
        for edge in synonymy["edges"]
    )
    graph = {
        "directed": False,
        "synonymy_threshold": 0.8,
        "llm_model": "gemini-3.5-flash",
        "embedding_model": model,
        "nodes": list(nodes.values()),
        "edges": edges,
    }
    OUT.write_text(json.dumps(graph, ensure_ascii=False), encoding="utf-8")
    print(f"nodos {len(graph['nodes'])} aristas {len(graph['edges'])}")


if __name__ == "__main__":
    main()
