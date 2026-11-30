#!/usr/bin/env python3
"""Comprueba que el informe de Flash existe y da una decisión."""

from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "informe-flash.md"


def main() -> None:
    text = PATH.read_text(encoding="utf-8")
    assert "Decisión de esta muestra" in text
    assert "seguir con Flash" in text or "OpenIE en un modelo más capaz" in text
    print("informe-flash.md con decision")


if __name__ == "__main__":
    main()
