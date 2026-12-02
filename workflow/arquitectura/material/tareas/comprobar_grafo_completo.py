#!/usr/bin/env python3
"""Valida el grafo 0,95 y el grafo histórico de la línea base."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def revisar(ruta: Path, umbral: float) -> tuple[int, int]:
    graph = json.loads(ruta.read_text(encoding="utf-8"))
    assert graph["directed"] is False
    assert graph["synonymy_threshold"] == umbral
    assert graph["llm_model"].strip() and graph["embedding_model"].strip()
    kinds = {e["kind"] for e in graph["edges"]}
    assert kinds == {"relation", "context", "synonymy"}
    nodes = {n["kind"] for n in graph["nodes"]}
    assert nodes == {"entity", "passage"}
    return len(graph["nodes"]), len(graph["edges"])


def main() -> None:
    n095, e095 = revisar(ROOT / "extraido" / "grafo-umbral-095.json", 0.95)
    n08, e08 = revisar(ROOT / "extraido" / "grafo-completo.json", 0.8)
    print(
        f"grafo-umbral-095 nodos={n095} aristas={e095}; "
        f"grafo-completo nodos={n08} aristas={e08}"
    )


if __name__ == "__main__":
    main()
