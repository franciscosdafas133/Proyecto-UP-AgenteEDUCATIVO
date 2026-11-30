#!/usr/bin/env python3
"""Hay una lectura cruda, no vacía, por cada pregunta."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MSG = ROOT / "extraido" / "lectura" / "mensajes.json"
UNA = ROOT / "extraido" / "lectura" / "lectura-una.json"
OUT = ROOT / "extraido" / "lectura" / "lectura-cruda.json"


def main() -> None:
    messages = json.loads(MSG.read_text(encoding="utf-8"))["items"]
    una = json.loads(UNA.read_text(encoding="utf-8"))
    data = json.loads(OUT.read_text(encoding="utf-8"))
    assert data["model"] == "gemini-3.5-flash"
    assert set(data["items"]) == set(messages)
    assert data["items"][una["id"]]["raw"] == una["raw"]
    for qid, item in data["items"].items():
        assert isinstance(item["raw"], str) and item["raw"].strip()
    print(f"lecturas crudas {len(data['items'])}")


if __name__ == "__main__":
    main()
