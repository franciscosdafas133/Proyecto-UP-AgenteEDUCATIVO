#!/usr/bin/env python3
"""Cada pregunta tiene exactamente los cinco pasajes del ranking, en ese orden."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PREG = ROOT / "extraido" / "lectura" / "preguntas.jsonl"
PPR = ROOT / "extraido" / "lectura" / "ppr.json"
CORPUS = ROOT / "extraido" / "2026-1" / "corpus-grafo.jsonl"
OUT = ROOT / "extraido" / "lectura" / "pasajes-cinco.json"


def main() -> None:
    questions = [json.loads(ln) for ln in PREG.read_text(encoding="utf-8").splitlines() if ln.strip()]
    ranking = json.loads(PPR.read_text(encoding="utf-8"))["items"]
    corpus = {
        json.loads(ln)["id"]
        for ln in CORPUS.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    }
    data = json.loads(OUT.read_text(encoding="utf-8"))
    assert data["qa_top_k"] == 5
    assert set(data["items"]) == {row["id"] for row in questions}
    for row in questions:
        gold = [hit["passage_id"] for hit in ranking[row["id"]]["ranking"][:5]]
        got = data["items"][row["id"]]
        assert got == gold
        assert len(got) == 5
        assert all(pid in corpus for pid in got)
    print(f"cinco pasajes {len(questions)}")


if __name__ == "__main__":
    main()
