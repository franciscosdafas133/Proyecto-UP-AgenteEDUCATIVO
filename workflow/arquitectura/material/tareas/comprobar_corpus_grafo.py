#!/usr/bin/env python3
"""El corpus congelado para el grafo coincide con los pasajes y no trae vectores."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "extraido" / "corpus-grafo.jsonl"
PASAJES = ROOT / "extraido" / "pasajes.jsonl"


def main() -> None:
    base = [json.loads(ln) for ln in PASAJES.read_text(encoding="utf-8").splitlines() if ln.strip()]
    rows = [json.loads(ln) for ln in CORPUS.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(rows) == len(base) >= 100
    ids = [r["id"] for r in rows]
    assert ids == [r["id"] for r in base]
    assert len(set(ids)) == len(ids)
    for row in rows:
        assert row["title"].strip() and row["text"].strip()
        assert row["source_id"].startswith("material-nivelacion-2026-1#p")
        assert "embedding" not in row
    print(f"{len(rows)} pasajes congelados para el grafo")


if __name__ == "__main__":
    main()
