#!/usr/bin/env python3
"""Comprueba que Flash respondió en la llamada de conexión."""

import json
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "extraido" / "ping-flash.json"


def main() -> None:
    data = json.loads(PATH.read_text(encoding="utf-8"))
    assert data["ok"] is True
    assert data["model"] == "gemini-3.5-flash"
    assert data["reply"].strip()
    print(f"ping flash ok modelo {data['model']}")


if __name__ == "__main__":
    main()
