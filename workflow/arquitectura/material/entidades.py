"""Clave de entidad y qué frases se conservan en la sinonimia."""

from __future__ import annotations

import re
import unicodedata

# Pronombres que el curso enseña. No se descartan por ser cortos.
PRONOMBRES = {
    "yo", "tú", "tu", "vos", "usted", "él", "ella", "ello",
    "nosotros", "nosotras", "vosotros", "vosotras", "ustedes", "ellos", "ellas",
    "me", "te", "se", "nos", "os", "le", "les", "lo", "la", "los", "las",
    "mí", "ti", "sí", "mi", "mis", "tus", "su", "sus",
    "que", "quien", "quienes", "cual", "cuales", "cuyo", "cuya", "cuyos", "cuyas",
}


def clave(nombre: str) -> str:
    texto = unicodedata.normalize("NFC", str(nombre)).casefold().strip()
    texto = re.sub(r"^[^\w]+|[^\w]+$", "", texto, flags=re.UNICODE)
    texto = re.sub(r"\s+", " ", texto)
    return texto


def letras(nombre: str) -> int:
    return len(re.findall(r"\w", str(nombre), flags=re.UNICODE))


def conservar(nombre: str) -> bool:
    if clave(nombre) in PRONOMBRES:
        return True
    return letras(nombre) > 2
