"""Revisar un texto: ubicar lo que escribió el alumno y partirlo en oraciones.

`ubicar` recibe el mensaje del alumno y lo que Luna copió de él (PLAN/2-CONTRATOS.md, `revisar_texto`) y devuelve el
texto tal como lo escribió el alumno, con sus espacios, saltos y errores. Si lo copiado no está o no es casi igual,
devuelve None para que Luna lo copie de nuevo. Qué es un texto lo decide Luna, no el largo ni las comillas.

Se compara por piezas (palabras y signos sueltos), sin tildes, mayúsculas, comillas ni espacios: así el tramo siempre
empieza y termina en el borde de una palabra y una diferencia de espacios o de tildes no lo pierde.
"""
from __future__ import annotations

import bisect
import difflib
import operator
import re
import unicodedata

COMILLAS = "\"'`´“”„‟«»‘’‚‛‹›"
UMBRAL = 0.85            # parecido mínimo, por letras, cuando Luna cambió algo al copiar
VECINOS = 2              # piezas de margen alrededor de un candidato
ANCLAS = 3               # palabras del inicio y del final de lo copiado que ubican candidatos
ALINEADAS = 0.5          # parte de lo copiado que debe calzar en su sitio, desde el inicio o el final
BORDE = 0.5              # parecido por letras para aceptar una palabra cambiada en un borde
TOPE_CANDIDATOS = 400    # más que esto es un texto tan repetido que no se puede ubicar con seguridad
TOPE_VENTANAS = 10       # zonas del mensaje que se comparan a fondo
TOPE_EXACTOS = 50        # apariciones exactas que se desempatan
TOPE_LETRAS = 400        # largo máximo de un trozo distinto que se compara letra por letra

_PIEZA = re.compile(r"[\w\u0300-\u036f]+|[^\w\s\x00]")


def _plegar(texto: str) -> str:
    return "".join(x for x in unicodedata.normalize("NFD", texto.lower()) if not unicodedata.combining(x))


def _piezas(texto: str) -> list[tuple[str, int, int, str]]:
    """(clave plegada, inicio, fin, tal cual) de cada palabra o signo, sin las comillas."""
    return [(_plegar(m.group()), m.start(), m.end(), m.group()) for m in _PIEZA.finditer(texto)
            if m.group() not in COMILLAS]


def _es_palabra(clave: str) -> bool:
    return clave[:1].isalnum()


def _exactos(claves: list[str], copiadas: list[str]) -> list[int]:
    """Dónde empieza cada aparición exacta, pieza a pieza (nunca a media palabra)."""
    junto = "\x00" + "\x00".join(claves) + "\x00"
    buscado = "\x00" + "\x00".join(copiadas) + "\x00"
    bordes, largo = [], 0
    for clave in claves:
        bordes.append(largo)
        largo += len(clave) + 1
    hallados, i = [], junto.find(buscado)
    while i >= 0 and len(hallados) < TOPE_EXACTOS:
        hallados.append(bisect.bisect_left(bordes, i))
        i = junto.find(buscado, i + 1)
    return hallados


def _en_su_sitio(claves: list[str], copiadas: list[str], desde: int) -> float:
    """Parte de lo copiado que coincide pieza a pieza si empieza en `desde` (barato, para podar)."""
    salto = max(0, -desde)
    iguales = sum(map(operator.eq, claves[desde + salto:desde + len(copiadas)], copiadas[salto:]))
    return iguales / len(copiadas)


def _candidatos(claves: list[str], copiadas: list[str]) -> list[tuple[int, int]] | None:
    """Tramos (desde, hasta) donde lo copiado calza en su sitio desde el inicio, el final o ambos a la vez."""
    n = len(copiadas)
    sitios: dict[str, list[int]] = {}
    for i, clave in enumerate(claves):
        sitios.setdefault(clave, []).append(i)
    palabras = [k for k, c in enumerate(copiadas) if _es_palabra(c)]
    inicios = {i - k for k in palabras[:ANCLAS] for i in sitios.get(copiadas[k], [])}
    finales = {i + (n - 1 - k) for k in palabras[-ANCLAS:] for i in sitios.get(copiadas[k], [])}
    if len(inicios) + len(finales) > TOPE_CANDIDATOS:
        return None
    por_inicio = {s: _en_su_sitio(claves, copiadas, s) for s in inicios}
    por_final = {e: _en_su_sitio(claves, copiadas, e - n + 1) for e in finales}
    tramos = [(s, s + n) for s, v in por_inicio.items() if v >= ALINEADAS]
    tramos += [(e - n + 1, e + 1) for e, v in por_final.items() if v >= ALINEADAS]
    holgura = max(VECINOS, n // 4)
    medias = [(s, v) for s, v in por_inicio.items() if v >= ALINEADAS / 3]
    for e, w in por_final.items():
        if w >= ALINEADAS / 3:
            tramos += [(s, e + 1) for s, v in medias if v + w >= ALINEADAS and abs(e - s + 1 - n) <= holgura]
    return tramos


def _ventanas(claves: list[str], copiadas: list[str]) -> list[tuple[int, int]] | None:
    """Zonas del mensaje donde puede estar lo copiado, o None si hay demasiadas para decidir."""
    tramos = _candidatos(claves, copiadas)
    if tramos is None:
        return None
    zonas: list[list[int]] = []
    for s, e in sorted(tramos):
        a, b = max(0, s - VECINOS), min(len(claves), e + VECINOS)
        if zonas and a <= zonas[-1][1]:
            zonas[-1][1] = max(zonas[-1][1], b)
        elif a < b:
            zonas.append([a, b])
    return [(a, b) for a, b in zonas[:TOPE_VENTANAS]]


def _letras_iguales(a: str, b: str) -> int:
    if len(a) + len(b) > TOPE_LETRAS:
        return 0
    return sum(m.size for m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks())


def _recortar(bloques: list[list], zona: list[str], copiadas: list[str]) -> list[list] | None:
    """Quita lo que sobra del mensaje en los bordes. None si a lo copiado le falta una palabra en un borde.

    Un cambio en el borde vale si se parece por letras («Hechó» y «Echó»); si no, es algo que sobra de un lado y falta
    del otro («Revisa:» y «Hola profe:»)."""
    for lado in (0, -1):
        while bloques:
            tipo, i1, i2, j1, j2 = bloques[lado]
            if tipo == "replace" and i2 - i1 > j2 - j1:
                i1, i2 = (i2 - (j2 - j1), i2) if lado == 0 else (i1, i1 + (j2 - j1))
                bloques[lado] = [tipo, i1, i2, j1, j2]
            de_zona, de_copia = "".join(zona[i1:i2]), "".join(copiadas[j1:j2])
            if tipo == "delete" or (tipo == "replace" and 2 * _letras_iguales(de_zona, de_copia)
                                    < BORDE * (len(de_zona) + len(de_copia))):
                if any(_es_palabra(c) for c in copiadas[j1:j2]):
                    return None
                bloques.pop(lado)
                continue
            if tipo == "insert" and any(_es_palabra(c) for c in copiadas[j1:j2]):
                return None
            break
    return bloques or None


def _comparar(zona: list[str], copiadas: list[str], base: int) -> tuple[float, int, int] | None:
    """(parecido por letras, primera pieza, última pieza) del mejor tramo de la zona, o None si no calza en un borde."""
    bloques = [list(b) for b in difflib.SequenceMatcher(None, zona, copiadas, autojunk=False).get_opcodes()]
    bloques = _recortar(bloques, zona, copiadas)
    if not bloques:
        return None
    iguales = total = 0
    for tipo, i1, i2, j1, j2 in bloques:
        de_zona, de_copia = "".join(zona[i1:i2]), "".join(copiadas[j1:j2])
        total += len(de_zona) + len(de_copia)
        iguales += 2 * (len(de_zona) if tipo == "equal" else _letras_iguales(de_zona, de_copia))
    primera = next(b[1] for b in bloques if b[2] > b[1])
    ultima = next(b[2] for b in reversed(bloques) if b[2] > b[1]) - 1
    return iguales / total, base + primera, base + ultima


def _parecidos(claves: list[str], copiadas: list[str]) -> tuple[int, int] | None:
    """Primera y última pieza del tramo casi igual a lo copiado; si hay empate, el primero."""
    mejor = None
    for a, b in _ventanas(claves, copiadas) or []:
        hallado = _comparar(claves[a:b], copiadas, a)
        if hallado and hallado[0] >= UMBRAL and (mejor is None or hallado[0] > mejor[0]):
            mejor = hallado
    return (mejor[1], mejor[2]) if mejor else None


def _desempatar(piezas: list, copia: list, inicios: list[int]) -> int:
    """De varias apariciones exactas, la que se escribe más igual a lo copiado (tildes incluidas)."""
    if len(inicios) == 1:
        return inicios[0]
    tal_cual = [p[3] for p in copia]
    puntaje = [sum(map(operator.eq, (p[3] for p in piezas[s:s + len(copia)]), tal_cual)) for s in inicios]
    return inicios[puntaje.index(max(puntaje))]


def ubicar(mensaje: str, copiado: str) -> dict | None:
    """{"texto": lo que escribió el alumno, "inicio": dónde empieza en el mensaje} o None si no está."""
    if not isinstance(mensaje, str) or not isinstance(copiado, str):
        return None
    piezas, copia = _piezas(mensaje), _piezas(copiado)
    if not piezas or not copia:
        return None
    claves, copiadas = [p[0] for p in piezas], [p[0] for p in copia]
    exactos = _exactos(claves, copiadas)
    if exactos:
        primera = _desempatar(piezas, copia, exactos)
        tramo = (primera, primera + len(copia) - 1)
    else:
        tramo = _parecidos(claves, copiadas)
    if tramo is None:
        return None
    inicio, fin = piezas[tramo[0]][1], piezas[tramo[1]][2]
    limpio = copiado.strip()
    if limpio[:1] in COMILLAS and inicio > 0 and mensaje[inicio - 1] in COMILLAS:
        inicio -= 1
    if limpio[-1:] in COMILLAS and fin < len(mensaje) and mensaje[fin] in COMILLAS:
        fin += 1
    return {"texto": mensaje[inicio:fin], "inicio": inicio}


# --- Oraciones ---

# Abreviaturas que van delante de un nombre o un número: nunca cierran una oración.
ANTEPUESTAS = {
    "sr", "sra", "srta", "sres", "dr", "dra", "lic", "ing", "prof", "profa", "mtro", "mtra", "arq", "av", "avda",
    "pág", "pag", "págs", "núm", "num", "nro", "dña", "sto", "sta", "gral", "mons", "pdte", "pdta", "cap", "vol",
    "fig", "art", "tel", "ud", "uds", "vd", "vds",
}
_FIN = re.compile(r"[.!?…]+[»\"”’')\]]*(?=\s|$)")
_BLANCO = re.compile(r"\n[ \t]*\n")
_MIRA = 40               # letras que se miran antes y después de cada signo


def _abreviatura_en_serie(previa: str, despues: str) -> bool:
    """«EE. UU.», «p. m.»: la pieza siguiente también es corta, con punto, y se escribe igual que la anterior."""
    sigue = re.match(r"\s*(\w{1,3})\.", despues)
    if not sigue:
        return False
    otra = sigue.group(1)
    return (previa.isupper() and otra.isupper()) or (len(previa) == len(otra) == 1 and previa.islower()
                                                     and otra.islower())


def _corta(texto: str, final) -> bool:
    """¿El signo cierra la oración? No si sigue minúscula, ni tras una abreviatura, una inicial o una viñeta."""
    despues = texto[final.end():final.end() + _MIRA]
    letra = re.search(r"\w", despues)
    if letra and letra.group().islower():
        return False
    if final.group().rstrip(COMILLAS + ")]") != ".":
        return True
    antes = texto[max(0, final.start() - _MIRA):final.start()]
    previa = re.search(r"(\w+)$", antes)
    if not previa:
        return True
    palabra = previa.group(1)
    if palabra.lower() in ANTEPUESTAS or (len(palabra) == 1 and palabra.isupper()):
        return False
    linea = antes[:previa.start()]
    al_comenzar = final.start() - _MIRA <= 0 or "\n" in linea
    if palabra.isdigit() and not linea.rsplit("\n", 1)[-1].strip() and al_comenzar:
        return False
    return not _abreviatura_en_serie(palabra, despues)


def oraciones(texto: str) -> list[dict]:
    """Oraciones del texto: [{"n", "texto", "inicio", "fin"}], con texto == texto_original[inicio:fin].

    Ante minúscula no se corta, aunque haya punto («Fui al cine. vi…» queda junta): el alumno pudo olvidar la mayúscula.
    """
    if not isinstance(texto, str):
        return []
    cortes = {f.end() for f in _FIN.finditer(texto) if _corta(texto, f)}
    cortes |= {b.start() for b in _BLANCO.finditer(texto)}
    partes, desde = [], 0
    for corte in sorted(cortes | {len(texto)}):
        trozo = texto[desde:corte]
        if trozo.strip():
            inicio = desde + len(trozo) - len(trozo.lstrip())
            fin = desde + len(trozo.rstrip())
            partes.append({"n": len(partes) + 1, "texto": texto[inicio:fin], "inicio": inicio, "fin": fin})
        desde = corte
    return partes


# --- Comprobar lo leído (tarea 09) y comparar versiones (tarea 16), aparte para no pasar de 300 líneas ---

from tutor.seguros import comprobar, revisar  # noqa: E402,F401
from tutor.versiones import comparar_versiones  # noqa: E402,F401
