#!/usr/bin/env python3
"""OpenIE del corpus: un resultado por pasaje, triples de 3 campos, sin embeddings."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "extraido" / "2026-1" / "corpus-grafo.jsonl"
OPENIE = ROOT / "extraido" / "openie-corpus.json"


def main() -> None:
    corpus = [json.loads(ln) for ln in CORPUS.read_text(encoding="utf-8").splitlines() if ln.strip()]
    data = json.loads(OPENIE.read_text(encoding="utf-8"))
    assert data["model"] == "gemini-3.5-flash"
    assert "embedding" not in data
    items = data["items"]
    assert len(items) == len(corpus)
    by_id = {item["id"]: item for item in items}
    assert set(by_id) == {row["id"] for row in corpus}
    bad = 0
    ok = 0
    for item in items:
        assert item["source_id"].startswith("material-nivelacion-2026-1#p")
        if not item["ok"]:
            continue
        ok += 1
        for tri in item["triples"]:
            if not (isinstance(tri, list) and len(tri) == 3 and all(isinstance(x, str) and x.strip() for x in tri)):
                bad += 1
    assert ok >= int(len(items) * 0.9)
    assert bad == 0
    print(f"openie {ok}/{len(items)} pasajes con JSON valido; modelo {data['model']}")


if __name__ == "__main__":
    main()
