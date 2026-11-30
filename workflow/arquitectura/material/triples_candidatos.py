#!/usr/bin/env python3
"""Los 5 triples más parecidos al vector de hechos de cada pregunta."""

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
VEC = ROOT / "extraido" / "vectores-pregunta.json"
EMB = ROOT / "extraido" / "embeddings.json"
OPENIE = ROOT / "extraido" / "openie-corpus.json"
OUT = ROOT / "extraido" / "triples-candidatos.json"
K = 5


def norm(matrix: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(matrix, axis=1, keepdims=True)
    n[n == 0] = 1.0
    return matrix / n


def main() -> None:
    vectors = json.loads(VEC.read_text(encoding="utf-8"))["items"]
    facts = json.loads(EMB.read_text(encoding="utf-8"))["fact"]
    triples = {}
    for item in json.loads(OPENIE.read_text(encoding="utf-8"))["items"]:
        if not item["ok"]:
            continue
        for i, tri in enumerate(item["triples"]):
            triples[f"{item['id']}#{i}"] = tri
    ids = [fid for fid in facts if fid in triples]
    matrix = norm(np.asarray([facts[fid] for fid in ids], dtype=np.float32))
    items = {}
    for qid, vecs in vectors.items():
        query = norm(np.asarray([vecs["hecho"]], dtype=np.float32))[0]
        scores = matrix @ query
        order = np.argsort(-scores)[:K]
        items[qid] = {
            "triples": [
                {"fact_id": ids[int(j)], "triple": triples[ids[int(j)]], "score": round(float(scores[int(j)]), 6)}
                for j in order
            ]
        }
    OUT.write_text(json.dumps({"linking_top_k": K, "items": items}, ensure_ascii=False), encoding="utf-8")
    print(f"candidatos {len(items)}")


if __name__ == "__main__":
    main()
