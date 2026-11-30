#!/usr/bin/env python3
"""El informe cierra la indexación del paper y deja la recuperación pendiente."""

from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "informe-indexacion.md"


def main() -> None:
    text = PATH.read_text(encoding="utf-8")
    for piece in ("relación", "contexto", "sinonimia", "0,8", "recuperación"):
        assert piece in text
    print("informe-indexacion.md cierra el grafo del paper; recuperacion pendiente")


if __name__ == "__main__":
    main()
