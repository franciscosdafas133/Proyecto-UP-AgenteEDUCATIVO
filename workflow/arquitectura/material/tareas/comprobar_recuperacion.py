#!/usr/bin/env python3
"""La salida de recuperación son como máximo 5 pasajes reales, con su fuente."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PPR = ROOT / "extraido" / "ppr.json"
CORPUS = ROOT / "extraido" / "2026-1" / "corpus-grafo.jsonl"
OUT = ROOT / "extraido" / "recuperacion.json"


def main() -> None:
    ranking = json.loads(PPR.read_text(encoding="utf-8"))["items"]
    corpus = {
        json.loads(ln)["id"]: json.loads(ln)
        for ln in CORPUS.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    }
    data = json.loads(OUT.read_text(encoding="utf-8"))
    assert data["qa_top_k"] == 5
    assert set(data["items"]) == set(ranking)
    for qid, item in data["items"].items():
        passages = item["pasajes"]
        assert 1 <= len(passages) <= 5
        order = [row["passage_id"] for row in ranking[qid]["ranking"]]
        got = [row["passage_id"] for row in passages]
        assert got == order[: len(got)]
        for row in passages:
            src = corpus[row["passage_id"]]
            assert row["source_id"] == src["source_id"]
            assert row["page"] == src["page"]
    print(f"recuperacion de {len(data['items'])} preguntas, qa_top_k 5")


if __name__ == "__main__":
    main()
