#!/usr/bin/env python3
"""Comprueba el índice local y, si falta, lo descarga.

PLUMA_INDICE_URL es la base (sin barra final). Cada archivo del manifiesto
se pide como {URL}/{ruta}. No imprime el contenido.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MANIFIESTO = ROOT / "extraido" / "manifiesto-indice.json"


def sha256(ruta: Path) -> str:
    digest = hashlib.sha256()
    with ruta.open("rb") as archivo:
        for bloque in iter(lambda: archivo.read(1024 * 1024), b""):
            digest.update(bloque)
    return digest.hexdigest()


def descargar(url: str, destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_suffix(destino.suffix + ".parcial")
    urllib.request.urlretrieve(url, temporal)
    temporal.replace(destino)


def asegurar(destino: Path, manifiesto: Path) -> None:
    datos = json.loads(manifiesto.read_text(encoding="utf-8"))
    base = os.environ.get("PLUMA_INDICE_URL", "").strip().rstrip("/")
    for item in datos["archivos"]:
        if not item.get("obligatorio", True):
            continue
        ruta = destino / item["ruta"]
        if not ruta.is_file():
            if not base:
                raise SystemExit(
                    f"falta {item['ruta']}. Colócalo en {destino} o define PLUMA_INDICE_URL."
                )
            descargar(f"{base}/{item['ruta']}", ruta)
        digest = sha256(ruta)
        if digest != item["sha256"] or ruta.stat().st_size != item["bytes"]:
            raise SystemExit(f"el hash de {item['ruta']} no coincide con el manifiesto")
    print("indice verificado")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--destino", type=Path, default=ROOT / "extraido")
    parser.add_argument("--manifiesto", type=Path, default=None)
    args = parser.parse_args()
    manifiesto = args.manifiesto or (args.destino / "manifiesto-indice.json")
    if not manifiesto.is_file():
        manifiesto = MANIFIESTO
    asegurar(args.destino, manifiesto)


if __name__ == "__main__":
    main()
