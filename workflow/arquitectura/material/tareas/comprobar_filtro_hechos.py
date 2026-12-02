#!/usr/bin/env python3
"""El filtro deja como máximo 4 triples y solo elige entre los candidatos."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CAND = ROOT / "extraido" / "triples-candidatos.json"
OUT = ROOT / "extraido" / "triples-filtrados.json"


def main() -> None:
    candidates = json.loads(CAND.read_text(encoding="utf-8"))["items"]
    data = json.loads(OUT.read_text(encoding="utf-8"))
    assert data["max_facts"] == 4
    assert data["model"] == "gemini-3.5-flash"
    assert set(data["items"]) == set(candidates)
    for qid, item in data["items"].items():
        allowed = {row["fact_id"] for row in candidates[qid]["triples"]}
        kept = item["fact_ids"]
        assert len(kept) <= 4
        assert len(kept) == len(set(kept))
        assert set(kept) <= allowed
    print(f"filtro de {len(data['items'])} preguntas, maximo 4")


if __name__ == "__main__":
    main()
