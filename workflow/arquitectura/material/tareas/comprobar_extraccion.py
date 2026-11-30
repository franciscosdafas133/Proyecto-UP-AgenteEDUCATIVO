#!/usr/bin/env python3
"""Comprueba que paginas.jsonl tiene las 168 páginas del PDF."""

import json
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "extraido" / "paginas.jsonl"


def main() -> None:
    rows = [json.loads(ln) for ln in PATH.read_text(encoding="utf-8").splitlines() if ln.strip()]
    pages = [r["page"] for r in rows]
    assert pages == list(range(1, 169)), pages[:5]
    assert all("text" in r for r in rows)
    nonempty = sum(1 for r in rows if r["text"].strip())
    assert nonempty >= 150
    print(f"168 paginas en {PATH.name}; {nonempty} con texto")


if __name__ == "__main__":
    main()
