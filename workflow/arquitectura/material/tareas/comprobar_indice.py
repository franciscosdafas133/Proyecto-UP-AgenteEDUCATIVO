#!/usr/bin/env python3
"""El grafo reconstruido no cambia de una corrida a la otra. Los pronombres de la lección se quedan."""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from entidades import conservar
from run_indexacion import reconstruir


def main() -> None:
    assert conservar("él")
    assert conservar("yo")
    assert conservar("que")
    assert not conservar("a")
    uno = Path(tempfile.mkdtemp()) / "grafo.json"
    digest = reconstruir(uno, 0.95)
    dos = Path(tempfile.mkdtemp()) / "grafo.json"
    assert digest == reconstruir(dos, 0.95)
    assert uno.read_bytes() == dos.read_bytes()
    oficial = Path(__file__).resolve().parent.parent / "extraido" / "grafo-umbral-095.json"
    import hashlib
    assert digest == hashlib.sha256(oficial.read_bytes()).hexdigest()
    print(f"hash estable {uno.stat().st_size} bytes")


if __name__ == "__main__":
    main()
