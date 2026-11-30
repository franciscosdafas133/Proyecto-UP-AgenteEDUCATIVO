#!/usr/bin/env python3
"""Sinonimia no dirigida: KNN de frases y umbral 0,8, como el código del paper."""

import json
import re
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
EMB = ROOT / "extraido" / "embeddings.json"
OUT = ROOT / "extraido" / "aristas-sinonimia.json"
TOPK = 2047
THRESHOLD = 0.8
MAX_NEIGHBORS = 100


def keep(name: str) -> bool:
    return len(re.sub(r"[^A-Za-z0-9]", "", name)) > 2


def main() -> None:
    entities = json.loads(EMB.read_text(encoding="utf-8"))["entity"]
    names = list(entities)
    matrix = np.asarray([entities[name] for name in names], dtype=np.float32)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    matrix = matrix / norms
    scores = matrix @ matrix.T
    np.fill_diagonal(scores, -1.0)
    k = min(TOPK, len(names) - 1)
    best = {}
    for i, name in enumerate(names):
        if not keep(name):
            continue
        order = np.argpartition(-scores[i], kth=k - 1)[:k]
        order = order[np.argsort(-scores[i, order])]
        added = 0
        for j in order:
            score = float(scores[i, j])
            other = names[int(j)]
            if score < THRESHOLD or added >= MAX_NEIGHBORS:
                break
            if other == name or not other.strip():
                continue
            pair = tuple(sorted((name, other)))
            best[pair] = max(best.get(pair, 0.0), score)
            added += 1
    edges = [
        {"kind": "synonymy", "source": a, "target": b, "score": round(score, 6)}
        for (a, b), score in sorted(best.items())
    ]
    OUT.write_text(
        json.dumps(
            {
                "umbral": THRESHOLD,
                "directed": False,
                "topk": TOPK,
                "entity_ids": names,
                "edges": edges,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"sinonimia {len(edges)} aristas")


if __name__ == "__main__":
    main()
