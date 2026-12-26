#!/usr/bin/env python3
"""Comprueba un lote de OpenIE: cobertura del rango, triples de 3 campos y anclaje."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "extraido" / "2026-1" / "corpus-grafo.jsonl"


def norm(text: str) -> str:
    return " ".join(text.casefold().split())


def main() -> None:
    start, end = int(sys.argv[1]), int(sys.argv[2])
    corpus = [json.loads(ln) for ln in CORPUS.read_text(encoding="utf-8").splitlines() if ln.strip()]
    slice_rows = corpus[start - 1 : end]
    path = ROOT / "extraido" / f"openie-lote-{start}-{end}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["model"] == "gemini-3.5-flash"
    assert data["rango"] == [start, end]
    by_id = {item["id"]: item for item in data["items"]}
    assert set(by_id) == {row["id"] for row in slice_rows}
    texts = {row["id"]: norm(row["title"] + "\n" + row["text"]) for row in slice_rows}
    ok = 0
    triples = 0
    anchored = 0
    for row in slice_rows:
        item = by_id[row["id"]]
        if not item["ok"]:
            continue
        ok += 1
        blob = texts[row["id"]]
        for tri in item["triples"]:
            assert isinstance(tri, list) and len(tri) == 3 and all(isinstance(x, str) and x.strip() for x in tri)
            triples += 1
            if norm(tri[0]) in blob and norm(tri[2]) in blob:
                anchored += 1
    assert ok >= int(len(slice_rows) * 0.9)
    assert triples > 0
    ratio = anchored / triples
    assert ratio >= 0.7, f"anclaje {ratio:.0%}"
    print(f"lote {start}-{end}: {ok}/{len(slice_rows)} json; anclados {anchored}/{triples}")


if __name__ == "__main__":
    main()
