#!/usr/bin/env python3
"""Hay un vector por pasaje, por frase y por triple. No calcula sinonimia."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATH = ROOT / "extraido" / "embeddings.json"
OPENIE = ROOT / "extraido" / "openie-corpus.json"


def main() -> None:
    data = json.loads(PATH.read_text(encoding="utf-8"))
    openie = json.loads(OPENIE.read_text(encoding="utf-8"))
    assert data["model"].strip()
    dim = None

    def check(vec: list) -> None:
        nonlocal dim
        assert isinstance(vec, list) and len(vec) >= 8
        assert all(isinstance(x, (int, float)) for x in vec)
        dim = dim or len(vec)
        assert len(vec) == dim

    ids = [item["id"] for item in openie["items"]]
    assert set(data["passage"]) == set(ids)
    for vec in data["passage"].values():
        check(vec)
    entities = set()
    facts = 0
    for item in openie["items"]:
        if not item["ok"]:
            continue
        for tri in item["triples"]:
            facts += 1
            entities.add(tri[0])
            entities.add(tri[2])
    assert set(data["entity"]) == entities
    for vec in data["entity"].values():
        check(vec)
    assert len(data["fact"]) == facts
    for vec in data["fact"].values():
        check(vec)
    print(f"embeddings modelo {data['model']} dim {dim}; pasajes {len(ids)} frases {len(entities)} triples {facts}")


if __name__ == "__main__":
    import indice_actual
    indice_actual.saltar_sin_grafo("comprobar_embeddings")
    main()
