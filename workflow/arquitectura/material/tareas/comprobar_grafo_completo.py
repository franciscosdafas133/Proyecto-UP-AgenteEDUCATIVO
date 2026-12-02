#!/usr/bin/env python3
"""El grafo guardado tiene relación, contexto y sinonimia, y el registro de modelos."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATH = ROOT / "extraido" / "grafo-umbral-095.json"


def main() -> None:
    graph = json.loads(PATH.read_text(encoding="utf-8"))
    assert graph["directed"] is False
    assert graph["synonymy_threshold"] == 0.95
    assert graph["llm_model"].strip() and graph["embedding_model"].strip()
    kinds = {e["kind"] for e in graph["edges"]}
    assert kinds == {"relation", "context", "synonymy"}
    nodes = {n["kind"] for n in graph["nodes"]}
    assert nodes == {"entity", "passage"}
    print(
        f"grafo completo nodos={len(graph['nodes'])} aristas={len(graph['edges'])} "
        f"llm={graph['llm_model']} embeddings={graph['embedding_model']}"
    )


if __name__ == "__main__":
    main()
