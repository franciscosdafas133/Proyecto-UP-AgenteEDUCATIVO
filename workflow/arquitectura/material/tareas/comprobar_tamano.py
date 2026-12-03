#!/usr/bin/env python3
"""Ningún archivo versionado en git puede pesar más de 5 MB (tarea 3.3)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

TOPE = 5 * 1024 * 1024
RAIZ = Path(__file__).resolve().parents[4]


def main() -> None:
    lista = subprocess.check_output(["git", "ls-files"], cwd=RAIZ, text=True).splitlines()
    grandes = []
    for relativo in lista:
        ruta = RAIZ / relativo
        if ruta.is_file() and ruta.stat().st_size > TOPE:
            grandes.append(f"{relativo} ({ruta.stat().st_size})")
    if grandes:
        print("archivos de más de 5 MB:", *grandes, sep="\n", file=sys.stderr)
        raise SystemExit(1)
    print(f"git ls-files: 0 archivos de más de 5 MB ({len(lista)} rastreados)")


if __name__ == "__main__":
    os.chdir(RAIZ)
    main()
