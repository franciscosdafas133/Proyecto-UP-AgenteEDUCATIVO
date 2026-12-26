#!/usr/bin/env python3
"""Une los cinco lotes de OpenIE en el orden del corpus."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CORPUS = ROOT / "extraido" / "2026-1" / "corpus-grafo.jsonl"
OUT = ROOT / "extraido" / "openie-corpus.json"
LOTES = [(1, 40), (41, 80), (81, 120), (121, 160), (161, 194)]


def main() -> None:
    corpus = [json.loads(ln) for ln in CORPUS.read_text(encoding="utf-8").splitlines() if ln.strip()]
    items = []
    for start, end in LOTES:
        lote = json.loads((ROOT / "extraido" / f"openie-lote-{start}-{end}.json").read_text(encoding="utf-8"))
        items.extend(lote["items"])
    by_id = {item["id"]: item for item in items}
    ordered = [by_id[row["id"]] for row in corpus]
    OUT.write_text(
        json.dumps({"model": "gemini-3.5-flash", "items": ordered}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"{len(ordered)} pasajes -> {OUT}")


if __name__ == "__main__":
    main()
