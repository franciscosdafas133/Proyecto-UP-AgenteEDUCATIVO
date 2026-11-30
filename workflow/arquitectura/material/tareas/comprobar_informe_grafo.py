#!/usr/bin/env python3
"""El informe del grafo existe y deja embeddings y recuperación para después."""

from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "informe-grafo.md"


def main() -> None:
    text = PATH.read_text(encoding="utf-8")
    assert "sin sinonimia" in text
    assert "embeddings" in text
    assert "recuperación" in text
    print("informe-grafo.md listo; embeddings y recuperacion quedan despues")


if __name__ == "__main__":
    main()
