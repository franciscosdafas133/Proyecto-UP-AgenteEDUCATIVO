#!/usr/bin/env python3
"""El OpenIE unido cubre los 194 pasajes, sin huecos entre lotes."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "extraido" / "2026-1" / "corpus-grafo.jsonl"
OPENIE = ROOT / "extraido" / "openie-corpus.json"
LOTES = [(1, 40), (41, 80), (81, 120), (121, 160), (161, 194)]


def main() -> None:
    corpus = [json.loads(ln) for ln in CORPUS.read_text(encoding="utf-8").splitlines() if ln.strip()]
    data = json.loads(OPENIE.read_text(encoding="utf-8"))
    assert len(data["items"]) == len(corpus) == 194
    assert [item["id"] for item in data["items"]] == [row["id"] for row in corpus]
    seen = []
    for start, end in LOTES:
        lote = json.loads((ROOT / "extraido" / f"openie-lote-{start}-{end}.json").read_text(encoding="utf-8"))
        seen.extend(item["id"] for item in lote["items"])
    assert seen == [row["id"] for row in corpus]
    print("openie-corpus.json cubre 194 pasajes en orden")


if __name__ == "__main__":
    main()
