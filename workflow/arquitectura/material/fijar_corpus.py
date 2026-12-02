#!/usr/bin/env python3
"""Copia pasajes.jsonl a corpus-grafo.jsonl, sin cambiar el texto."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "extraido" / "pasajes.jsonl"
DST = ROOT / "extraido" / "corpus-grafo.jsonl"


def main() -> None:
    rows = [json.loads(ln) for ln in SRC.read_text(encoding="utf-8").splitlines() if ln.strip()]
    with DST.open("w", encoding="utf-8") as fh:
        for row in rows:
            kept = {
                "id": row["id"],
                "title": row["title"],
                "text": row["text"],
                "page": row["page"],
                "words": row["words"],
                "source_id": row["source_id"],
            }
            fh.write(json.dumps(kept, ensure_ascii=False) + "\n")
    print(f"{len(rows)} pasajes -> {DST}")


if __name__ == "__main__":
    main()
