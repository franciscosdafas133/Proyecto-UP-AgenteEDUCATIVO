#!/usr/bin/env python3
"""Elige 20 pasajes repartidos por el documento para la prueba de Flash."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PASAJES = ROOT / "extraido" / "pasajes.jsonl"
OUT = ROOT / "extraido" / "muestra-20.jsonl"
N = 20


def main() -> None:
    items = [json.loads(ln) for ln in PASAJES.read_text(encoding="utf-8").splitlines() if ln.strip()]
    usable = [p for p in items if 100 <= p["words"] <= 260]
    pool = usable or items
    if len(pool) <= N:
        chosen = pool
    else:
        step = len(pool) / N
        chosen = [pool[min(len(pool) - 1, int(i * step))] for i in range(N)]
    with OUT.open("w", encoding="utf-8") as fh:
        for item in chosen:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")
    pages = [p["page"] for p in chosen]
    print(f"{len(chosen)} pasajes -> {OUT} paginas {pages[0]}-{pages[-1]}")


if __name__ == "__main__":
    main()
