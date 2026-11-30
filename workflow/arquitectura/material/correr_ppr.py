#!/usr/bin/env python3
"""PageRank no dirigido, amortiguación 0,5. Sin triples, solo similitud de pasajes."""

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
SEM = ROOT / "extraido" / "semillas.json"
VEC = ROOT / "extraido" / "vectores-pregunta.json"
EMB = ROOT / "extraido" / "embeddings.json"
GRAFO = ROOT / "extraido" / "grafo-completo.json"
OUT = ROOT / "extraido" / "ppr.json"
DAMPING = 0.5


def unit(vec: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(vec)
    return vec if n == 0 else vec / n


def pagerank(weights: np.ndarray, reset: np.ndarray, damping: float = DAMPING) -> np.ndarray:
    degree = weights.sum(axis=1)
    reset = np.where(reset < 0, 0, reset)
    if reset.sum() <= 0:
        reset = np.ones(len(reset))
    reset = reset / reset.sum()
    rank = reset.copy()
    inv = np.zeros_like(degree)
    np.divide(1.0, degree, out=inv, where=degree > 0)
    for _ in range(40):
        walk = weights.T @ (rank * inv)
        rank = (1 - damping) * reset + damping * walk
    return rank


def main() -> None:
    seeds = json.loads(SEM.read_text(encoding="utf-8"))["items"]
    queries = json.loads(VEC.read_text(encoding="utf-8"))["items"]
    passages = json.loads(EMB.read_text(encoding="utf-8"))["passage"]
    graph = json.loads(GRAFO.read_text(encoding="utf-8"))
    passage_ids = [node["id"] for node in graph["nodes"] if node["kind"] == "passage"]
    names = [node["id"] for node in graph["nodes"]]
    index = {name: i for i, name in enumerate(names)}
    size = len(names)
    weights = np.zeros((size, size), dtype=np.float32)
    for edge in graph["edges"]:
        a = index.get(edge["source"])
        b = index.get(edge["target"])
        if a is None or b is None or a == b:
            continue
        weight = float(edge.get("score") or 1.0)
        weights[a, b] += weight
        weights[b, a] += weight
    passage_matrix = np.asarray([passages[pid] for pid in passage_ids], dtype=np.float32)
    passage_matrix = passage_matrix / np.maximum(np.linalg.norm(passage_matrix, axis=1, keepdims=True), 1e-8)
    items = {}
    for qid, seed in seeds.items():
        query = unit(np.asarray(queries[qid]["pasaje"], dtype=np.float32))
        dense = passage_matrix @ query
        order = np.argsort(-dense)
        if seed["camino"] == "solo_pasajes":
            ranking = [
                {"passage_id": passage_ids[int(j)], "score": round(float(dense[int(j)]), 6)}
                for j in order[:200]
            ]
        else:
            reset = np.zeros(size, dtype=np.float32)
            for phrase in seed["frases"]:
                node = index.get(phrase["frase"])
                if node is not None:
                    reset[node] = phrase["score"]
            lo, hi = float(dense.min()), float(dense.max())
            span = hi - lo if hi > lo else 1.0
            scaled = (dense - lo) / span * 0.05
            for pid, score in zip(passage_ids, scaled):
                reset[index[pid]] = float(score)
            rank = pagerank(weights, reset)
            passage_rank = [(pid, float(rank[index[pid]])) for pid in passage_ids]
            passage_rank.sort(key=lambda row: row[1], reverse=True)
            ranking = [{"passage_id": pid, "score": round(score, 6)} for pid, score in passage_rank[:200]]
        items[qid] = {"camino": seed["camino"], "ranking": ranking}
        print(f"{qid} {seed['camino']} primero {ranking[0]['passage_id']}", flush=True)
    OUT.write_text(
        json.dumps({"damping": DAMPING, "directed": False, "items": items}, ensure_ascii=False),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
