#!/usr/bin/env python3
"""Comprueba pasajes con título, texto y source_id trazable a una página."""

import json
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "extraido" / "pasajes.jsonl"


def main() -> None:
    rows = [json.loads(ln) for ln in PATH.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(rows) >= 20
    for row in rows:
        assert row["title"].strip()
        assert row["text"].strip()
        assert row["source_id"].startswith("material-nivelacion-2026-1#p")
        assert isinstance(row["page"], int)
    print(f"{len(rows)} pasajes con title text source_id")


if __name__ == "__main__":
    main()
