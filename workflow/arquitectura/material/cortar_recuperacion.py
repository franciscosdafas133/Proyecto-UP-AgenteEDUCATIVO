#!/usr/bin/env python3
"""Corta el ranking a 5 pasajes y adjunta la fuente."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PPR = ROOT / "extraido" / "ppr.json"
CORPUS = ROOT / "extraido" / "corpus-grafo.jsonl"
OUT = ROOT / "extraido" / "recuperacion.json"


def main() -> None:
    ranking = json.loads(PPR.read_text(encoding="utf-8"))["items"]
    corpus = {
        json.loads(ln)["id"]: json.loads(ln)
        for ln in CORPUS.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    }
    items = {}
    for qid, item in ranking.items():
        pasajes = []
        for row in item["ranking"][:5]:
            src = corpus[row["passage_id"]]
            pasajes.append(
                {
                    "passage_id": row["passage_id"],
                    "source_id": src["source_id"],
                    "page": src["page"],
                    "score": row["score"],
                }
            )
        items[qid] = {"pasajes": pasajes}
    OUT.write_text(json.dumps({"qa_top_k": 5, "items": items}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"recuperacion {len(items)}")


if __name__ == "__main__":
    main()
