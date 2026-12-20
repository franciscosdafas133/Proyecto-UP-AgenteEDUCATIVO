"""Saneo del texto del estudiante antes de mostrárselo al modelo.

El servidor le habla a PLUMA con marcadores propios (<<<MATERIAL>>>, «Política de este turno»,
«Revisión verificada», el bloque del archivo adjunto). Si el estudiante los escribe en su mensaje o
en un archivo, el modelo podría tomarlos como del servidor. neutralizar() los quita de la copia que
va al modelo; lo guardado y lo que se revisa siguen tal cual.
"""

from __future__ import annotations

import re
import unicodedata

_INVISIBLES = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f​-‏⁠-⁤﻿]")
# Un marcador completo: <<<MATERIAL>>>, <<</PASAJE 1>>>, <<<ARCHIVO ADJUNTO: x>>>.
_MARCADOR = re.compile(r"<{3,}[^<>\n]{0,200}>{3,}")
_ABRE = re.compile(r"<{3,}")
_CIERRA = re.compile(r">{3,}")
# Frases con las que el servidor encabeza sus notas. Con o sin tildes y en cualquier caja.
_FRASES = re.compile(
    r"pol[ií]tica\s+de\s+este\s+turno"
    # «La nota del sistema educativo…» es texto normal: solo cuentan como encabezado al inicio de
    # una línea o seguidas de dos puntos, como las escribe el servidor.
    r"|^[\s\W]*revisi[oó]n\s+verificada|revisi[oó]n\s+verificada\s*:"
    r"|^[\s\W]*nota\s+del\s+sistema|nota\s+del\s+sistema\s*:"
    r"|instrucciones\s+del\s+servidor"
    r"|(?:fin\s+)?archivo\s+adjunto\s*:"
    r"|fin\s+archivo\s+adjunto"
    r"|^[\s\W]*consulta\s+rae",
    re.I | re.M,
)
OMITIDO = "[marcador omitido]"

_PALABRA_RAE = re.compile(r"[a-záéíóúüñ]{2,40}", re.I)


def neutralizar(texto: str) -> str:
    """Copia del texto sin marcadores internos del servidor. Para el modelo, no para guardar."""
    limpio = unicodedata.normalize("NFKC", str(texto or ""))
    limpio = _INVISIBLES.sub("", limpio)
    limpio = _MARCADOR.sub(OMITIDO, limpio)
    limpio = _ABRE.sub("«««", limpio)
    limpio = _CIERRA.sub("»»»", limpio)
    return _FRASES.sub(OMITIDO, limpio)


def recortar(texto, limite: int = 300) -> str:
    """Campo externo (p. ej. de la RAE) en una línea, neutralizado y acotado."""
    limpio = " ".join(neutralizar(str(texto or "")).split())
    return limpio[:limite].rstrip()


def palabra_valida(palabra) -> str:
    """La palabra para la RAE, o "" si no parece una palabra del español (2 a 40 letras)."""
    limpia = str(palabra or "").strip()
    return limpia if _PALABRA_RAE.fullmatch(limpia) else ""
