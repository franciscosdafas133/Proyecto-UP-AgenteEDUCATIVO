#!/usr/bin/env python3
"""La primera pregunta ya tiene una lectura cruda, no vacía."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MSG = ROOT / "extraido" / "lectura" / "mensajes.json"
OUT = ROOT / "extraido" / "lectura" / "lectura-una.json"


def main() -> None:
    messages = json.loads(MSG.read_text(encoding="utf-8"))["items"]
    first = next(iter(messages))
    data = json.loads(OUT.read_text(encoding="utf-8"))
    assert data["model"] == "gemini-3.5-flash"
    assert data["id"] == first
    assert isinstance(data["raw"], str) and data["raw"].strip()
    print(f"lectura de una {data['id']}")


if __name__ == "__main__":
    main()
