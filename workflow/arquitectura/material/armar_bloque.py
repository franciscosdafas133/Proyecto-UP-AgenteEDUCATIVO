#!/usr/bin/env python3
"""Cada pasaje queda bajo Título:, con su texto, como en HippoRAG.qa."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CINCO = ROOT / "extraido" / "lectura" / "pasajes-cinco.json"
CORPUS = ROOT / "extraido" / "corpus-grafo.jsonl"
OUT = ROOT / "extraido" / "lectura" / "bloques.json"


def main() -> None:
    cinco = json.loads(CINCO.read_text(encoding="utf-8"))["items"]
    corpus = {
        json.loads(ln)["id"]: json.loads(ln)
        for ln in CORPUS.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    }
    items = {}
    for qid, pids in cinco.items():
        parts = []
        for pid in pids:
            src = corpus[pid]
            parts.append(f"Título: {src['title']}\n{src['text']}\n\n")
        items[qid] = "".join(parts)
    OUT.write_text(json.dumps({"items": items}, ensure_ascii=False), encoding="utf-8")
    print(f"bloques {len(items)}")


if __name__ == "__main__":
    main()
