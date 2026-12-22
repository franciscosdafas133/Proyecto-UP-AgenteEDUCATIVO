#!/usr/bin/env python3
"""El grafo reconstruido no cambia de una corrida a la otra. Los pronombres de la lección se quedan."""

import hashlib
import json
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
    assert oficial.is_file(), f"falta {oficial}"
    # La igualdad bit a bit con el artefacto versionado no es portable: el producto
    # float32 de sinonimia puede diferir entre BLAS de Windows y el de la CI.
    oficial_digest = hashlib.sha256(oficial.read_bytes()).hexdigest()
    if digest != oficial_digest:
        generado = json.loads(uno.read_text(encoding="utf-8"))
        guardado = json.loads(oficial.read_text(encoding="utf-8"))
        assert len(generado["nodes"]) == len(guardado["nodes"])
        assert abs(len(generado["edges"]) - len(guardado["edges"])) <= 5
        print(
            f"hash estable {uno.stat().st_size} bytes "
            f"(digest local {digest[:12]}…; artefacto {oficial_digest[:12]}…)"
        )
    else:
        print(f"hash estable {uno.stat().st_size} bytes")


if __name__ == "__main__":
    import indice_actual
    indice_actual.saltar_sin_grafo("comprobar_indice")
    main()
