#!/usr/bin/env python3
"""Hasta 5 triples por pregunta, ordenados por similitud, y existen en el índice."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PREG = ROOT / "extraido" / "preguntas.jsonl"
EMB = ROOT / "extraido" / "embeddings.json"
OUT = ROOT / "extraido" / "triples-candidatos.json"


def main() -> None:
    questions = [json.loads(ln)["id"] for ln in PREG.read_text(encoding="utf-8").splitlines() if ln.strip()]
    facts = set(json.loads(EMB.read_text(encoding="utf-8"))["fact"])
    data = json.loads(OUT.read_text(encoding="utf-8"))
    assert data["linking_top_k"] == 5
    assert set(data["items"]) == set(questions)
    for item in data["items"].values():
        triples = item["triples"]
        assert len(triples) <= 5
        scores = [row["score"] for row in triples]
        assert scores == sorted(scores, reverse=True)
        for row in triples:
            assert row["fact_id"] in facts
    print(f"candidatos de {len(questions)} preguntas con linking_top_k 5")


if __name__ == "__main__":
    import indice_actual
    indice_actual.saltar_sin_grafo("comprobar_triples_candidatos")
    main()
