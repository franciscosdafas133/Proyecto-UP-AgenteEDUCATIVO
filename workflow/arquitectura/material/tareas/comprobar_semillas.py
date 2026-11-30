#!/usr/bin/env python3
"""Semillas: hasta 5 frases, y cada pasaje pesa su similitud por 0,05."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILT = ROOT / "extraido" / "triples-filtrados.json"
OUT = ROOT / "extraido" / "semillas.json"


def main() -> None:
    filtered = json.loads(FILT.read_text(encoding="utf-8"))["items"]
    data = json.loads(OUT.read_text(encoding="utf-8"))
    assert data["passage_node_weight"] == 0.05
    assert data["max_frases"] == 5
    assert set(data["items"]) == set(filtered)
    for qid, item in data["items"].items():
        assert len(item["frases"]) <= 5
        assert item["peso_pasaje"] == 0.05
        if not filtered[qid]["fact_ids"]:
            assert item["frases"] == []
            assert item["camino"] == "solo_pasajes"
        else:
            assert item["camino"] == "ppr"
    print(f"semillas de {len(data['items'])} preguntas")


if __name__ == "__main__":
    main()
