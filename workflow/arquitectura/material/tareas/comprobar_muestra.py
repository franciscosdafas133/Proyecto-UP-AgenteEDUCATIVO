#!/usr/bin/env python3
"""Comprueba que la muestra tiene 20 pasajes repartidos."""

import json
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "extraido" / "muestra-20.jsonl"


def main() -> None:
    rows = [json.loads(ln) for ln in PATH.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(rows) == 20
    pages = [r["page"] for r in rows]
    assert pages == sorted(pages)
    assert pages[-1] - pages[0] >= 40
    print(f"20 pasajes paginas {pages[0]}-{pages[-1]}")


if __name__ == "__main__":
    main()
