#!/usr/bin/env python3
"""Preguntas en español con pasajes de soporte que existen en el corpus."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PREG = ROOT / "extraido" / "preguntas.jsonl"
CORPUS = ROOT / "extraido" / "corpus-grafo.jsonl"


def main() -> None:
    ids = {
        json.loads(ln)["id"]
        for ln in CORPUS.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    }
    rows = [json.loads(ln) for ln in PREG.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(rows) >= 8
    assert any(row["sin_soporte"] for row in rows)
    assert any(len(row["soporte"]) >= 2 for row in rows)
    for row in rows:
        assert row["pregunta"].strip()
        assert isinstance(row["sin_soporte"], bool)
        for sid in row["soporte"]:
            assert sid in ids
        if row["sin_soporte"]:
            assert row["soporte"] == []
    print(f"{len(rows)} preguntas; soportes dentro del corpus")


if __name__ == "__main__":
    main()
