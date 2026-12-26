#!/usr/bin/env python3
"""PageRank con amortiguación 0,5. Sin triples filtrados no se recorre el grafo."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEM = ROOT / "extraido" / "semillas.json"
CORPUS = ROOT / "extraido" / "2026-1" / "corpus-grafo.jsonl"
OUT = ROOT / "extraido" / "ppr.json"


def main() -> None:
    seeds = json.loads(SEM.read_text(encoding="utf-8"))["items"]
    pages = {
        json.loads(ln)["id"]
        for ln in CORPUS.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    }
    data = json.loads(OUT.read_text(encoding="utf-8"))
    assert data["damping"] == 0.5
    assert data["directed"] is False
    assert set(data["items"]) == set(seeds)
    for qid, item in data["items"].items():
        assert item["camino"] == seeds[qid]["camino"]
        ranking = item["ranking"]
        assert ranking
        assert len(ranking) <= 200
        assert [row["score"] for row in ranking] == sorted(
            (row["score"] for row in ranking), reverse=True
        )
        for row in ranking:
            assert row["passage_id"] in pages
    print(f"ranking de {len(data['items'])} preguntas, damping 0.5")


if __name__ == "__main__":
    main()
