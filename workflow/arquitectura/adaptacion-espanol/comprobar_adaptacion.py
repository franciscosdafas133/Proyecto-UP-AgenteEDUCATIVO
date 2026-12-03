#!/usr/bin/env python3
"""La CI falla si el diff de la adaptación no está declarado.

El upstream vendido está fijado al commit d5c8329 (ver ORIGEN.md).
El marcador `adaptacion-sha256:` de cambios-de-adaptacion.md es el contrato.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

PIN = "d5c8329422e0a0b834a15874545cb6a74b4f9b26"
RAIZ = Path(__file__).resolve().parents[2]
UPSTREAM = RAIZ / "arquitectura" / "codigo" / "hipporag"
ADAPTACION = RAIZ / "arquitectura" / "adaptacion-espanol" / "hipporag"
CAMBIOS = RAIZ / "arquitectura" / "cambios-de-adaptacion.md"
OMITIR = {"outputs", "dataset", "__pycache__", ".git"}


def archivos(raiz: Path) -> dict[str, str]:
    salida: dict[str, str] = {}
    if not raiz.is_dir():
        return salida
    for ruta in raiz.rglob("*"):
        if not ruta.is_file():
            continue
        if any(parte in OMITIR for parte in ruta.parts):
            continue
        # Normalizar EOL: en Windows el working tree suele tener CRLF y en CI, LF.
        datos = ruta.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
        digest = hashlib.sha256(datos).hexdigest()
        salida[ruta.relative_to(raiz).as_posix()] = digest
    return salida


def firma() -> str:
    izq = archivos(UPSTREAM)
    der = archivos(ADAPTACION)
    digest = hashlib.sha256()
    for rel in sorted(set(izq) | set(der)):
        a = izq.get(rel, "-")
        b = der.get(rel, "-")
        if a == b:
            continue
        digest.update(rel.encode())
        digest.update(b"\0")
        digest.update(a.encode())
        digest.update(b"\0")
        digest.update(b.encode())
        digest.update(b"\0")
    return digest.hexdigest()


def declarada(texto: str) -> str:
    for linea in texto.splitlines():
        if linea.startswith("adaptacion-sha256:"):
            return linea.split(":", 1)[1].strip()
    return ""


def main() -> None:
    origen = (UPSTREAM / "ORIGEN.md").read_text(encoding="utf-8")
    if PIN not in origen:
        raise SystemExit(f"el upstream no está fijado a {PIN}")
    calculada = firma()
    texto = CAMBIOS.read_text(encoding="utf-8")
    esperada = declarada(texto)
    if esperada != calculada:
        print(f"diff no declarado. calculada {calculada}", file=sys.stderr)
        raise SystemExit(1)
    print(f"adaptacion declarada {calculada}")


if __name__ == "__main__":
    main()
