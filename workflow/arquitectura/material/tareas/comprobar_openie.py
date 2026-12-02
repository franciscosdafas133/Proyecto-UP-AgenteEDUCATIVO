#!/usr/bin/env python3
"""Comprueba la salida de Flash: JSON, entidades y triples de 3 campos."""

import json
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "extraido" / "muestra-openie.json"


def anchored(text: str, value: str) -> bool:
    return value.casefold() in text.casefold()


def main() -> None:
    data = json.loads(PATH.read_text(encoding="utf-8"))
    items = data["items"]
    assert data["model"] == "gemini-3.5-flash"
    assert len(items) == 20
    ok = 0
    bad_shape = 0
    for item in items:
        assert "ok" in item and "named_entities" in item and "triples" in item
        if not item["ok"]:
            continue
        ok += 1
        for ent in item["named_entities"]:
            if not isinstance(ent, str):
                bad_shape += 1
        for tri in item["triples"]:
            if not (isinstance(tri, list) and len(tri) == 3 and all(isinstance(x, str) and x.strip() for x in tri)):
                bad_shape += 1
    assert ok >= 1
    assert bad_shape == 0
    print(f"{ok}/20 pasajes con JSON valido; modelo {data['model']}")


if __name__ == "__main__":
    main()
