#!/usr/bin/env python3
"""Semillas de frase (máximo 5) y peso 0,05 para los pasajes."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILT = ROOT / "extraido" / "triples-filtrados.json"
CAND = ROOT / "extraido" / "triples-candidatos.json"
OUT = ROOT / "extraido" / "semillas.json"


def main() -> None:
    filtered = json.loads(FILT.read_text(encoding="utf-8"))["items"]
    candidates = json.loads(CAND.read_text(encoding="utf-8"))["items"]
    items = {}
    for qid, item in filtered.items():
        chosen = set(item["fact_ids"])
        scores = {}
        counts = {}
        for row in candidates[qid]["triples"]:
            if row["fact_id"] not in chosen:
                continue
            for phrase in (row["triple"][0], row["triple"][2]):
                scores[phrase] = scores.get(phrase, 0.0) + row["score"]
                counts[phrase] = counts.get(phrase, 0) + 1
        ranked = sorted(
            ({"frase": phrase, "score": round(scores[phrase] / counts[phrase], 6)} for phrase in scores),
            key=lambda row: row["score"],
            reverse=True,
        )[:5]
        items[qid] = {
            "frases": ranked if chosen else [],
            "peso_pasaje": 0.05,
            "camino": "ppr" if chosen else "solo_pasajes",
        }
    OUT.write_text(
        json.dumps({"passage_node_weight": 0.05, "max_frases": 5, "items": items}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"semillas {len(items)}")


if __name__ == "__main__":
    main()
