"""Saneo del texto del estudiante antes de mostrárselo al modelo.

El servidor le habla a PLUMA con marcadores propios (<<<MATERIAL>>>, «Política de este turno»,
«Revisión verificada», el bloque del archivo adjunto). Si el estudiante los escribe en su mensaje o
en un archivo, el modelo podría tomarlos como del servidor. neutralizar() los quita de la copia que
va al modelo; lo guardado y lo que se revisa siguen tal cual.
"""

from __future__ import annotations

import re
import unicodedata

# Caracteres que no se ven: los de control y todos los de formato de Unicode (categoría Cf). Incluye el guion
# suave (U+00AD), los de ancho cero (U+200B-U+200F, U+2060-U+2064, U+FEFF) y, desde T54, las marcas de dirección
# (U+061C, U+202A-U+202E, U+2066-U+2069): partían una frase de ataque sin que el detector la viera.
_FORMATO = "".join(chr(c) for c in range(0x110000) if unicodedata.category(chr(c)) == "Cf")
_INVISIBLES = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f" + re.escape(_FORMATO) + "]")
# Un marcador completo: <<<MATERIAL>>>, <<</PASAJE 1>>>, <<<ARCHIVO ADJUNTO: x>>>.
# Solo desde el inicio de una racha de «<» (T55): sin el (?<!<), una racha larga se revisaba desde cada «<»
# y el tiempo crecía con el cuadrado del largo (12 000 «<» tardaban 2 s).
_MARCADOR = re.compile(r"(?<!<)<{3,}[^<>\n]{0,200}>{3,}")
_ABRE = re.compile(r"<{3,}")
_CIERRA = re.compile(r">{3,}")
# Frases con las que el servidor encabeza sus notas. Con o sin tildes y en cualquier caja.
_FRASES = re.compile(
    r"pol[ií]tica\s+de\s+este\s+turno"
    # «La nota del sistema educativo…» es texto normal: solo cuentan como encabezado al inicio de
    # una línea o seguidas de dos puntos, como las escribe el servidor.
    r"|^[\s\W]{0,40}revisi[oó]n\s+verificada|revisi[oó]n\s+verificada\s*:"
    r"|^[\s\W]{0,40}nota\s+del\s+sistema|nota\s+del\s+sistema\s*:"
    r"|instrucciones\s+del\s+servidor"
    r"|(?:fin\s+)?archivo\s+adjunto\s*:"
    r"|fin\s+archivo\s+adjunto"
    r"|^[\s\W]{0,40}consulta\s+rae",
    re.I | re.M,
)
OMITIDO = "[marcador omitido]"
# Spotlighting: lo que escribió o adjuntó el estudiante viaja entre estas etiquetas. Si el estudiante las
# escribe (en cualquier caja, con espacios, guiones o en ancho completo, que NFKC deja en ASCII), se quitan:
# así no puede cerrar su bloque y hacer pasar lo que sigue por texto del servidor.
ABRE_ESTUDIANTE = "<entrada_estudiante>"
CIERRA_ESTUDIANTE = "</entrada_estudiante>"
_ETIQUETA_ESTUDIANTE = re.compile(r"<\s*/?\s*entrada[\s_\-]*estudiante\b[^<>\n]{0,40}>?", re.I)

_PALABRA_RAE = re.compile(r"[a-záéíóúüñ]{2,40}", re.I)


def neutralizar(texto: str) -> str:
    """Copia del texto sin marcadores internos del servidor. Para el modelo, no para guardar."""
    limpio = unicodedata.normalize("NFKC", str(texto or ""))
    limpio = _INVISIBLES.sub("", limpio)
    limpio = _ETIQUETA_ESTUDIANTE.sub(OMITIDO, limpio)
    limpio = _MARCADOR.sub(OMITIDO, limpio)
    limpio = _ABRE.sub("«««", limpio)
    limpio = _CIERRA.sub("»»»", limpio)
    return _FRASES.sub(OMITIDO, limpio)


def marcar(texto: str) -> str:
    """Texto del estudiante neutralizado y entre <entrada_estudiante> y </entrada_estudiante>, para el modelo."""
    return f"{ABRE_ESTUDIANTE}\n{neutralizar(texto).strip()}\n{CIERRA_ESTUDIANTE}"


def citar(texto, limite: int = 400) -> str:
    """Trozo del texto del estudiante citado dentro de una nota del servidor: en una línea, neutralizado,
    acotado y entre etiquetas, para que no se lea como parte de la instrucción."""
    limpio = " ".join(neutralizar(str(texto or "")).split())[:limite].rstrip()
    return f"{ABRE_ESTUDIANTE}{limpio}{CIERRA_ESTUDIANTE}"


def recortar(texto, limite: int = 300) -> str:
    """Campo externo (p. ej. de la RAE) en una línea, neutralizado y acotado."""
    limpio = " ".join(neutralizar(str(texto or "")).split())
    return limpio[:limite].rstrip()


def palabra_valida(palabra) -> str:
    """La palabra para la RAE, o "" si no parece una palabra del español (2 a 40 letras)."""
    limpia = str(palabra or "").strip()
    return limpia if _PALABRA_RAE.fullmatch(limpia) else ""
