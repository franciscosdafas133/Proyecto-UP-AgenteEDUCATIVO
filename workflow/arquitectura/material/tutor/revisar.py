"""Revisar un texto: ubicar lo que escribió el alumno y partirlo en oraciones.

`ubicar` recibe el mensaje del alumno y lo que Luna copió de él (PLAN/2-CONTRATOS.md, `revisar_texto`) y devuelve el
texto tal como lo escribió el alumno, con sus espacios, saltos y errores. Si lo copiado no está o no es casi igual,
devuelve None para que Luna lo copie de nuevo. Qué es un texto lo decide Luna, no el largo ni las comillas.
"""
from __future__ import annotations

import bisect
import difflib
import re
import unicodedata

COMILLAS = "\"'`´“”„‟«»‘’‚‛‹›"
UMBRAL = 0.85            # parecido mínimo, sin tildes ni espacios, cuando Luna cambió algo al copiar
VECINOS = 2              # palabras de más o de menos que se prueban alrededor del largo copiado
ANCLAS = 3               # palabras del inicio y del final de lo copiado que sirven para ubicar candidatos
ALINEADAS = 0.5          # parte de las palabras que debe calzar en su sitio, desde el inicio o el final, para comparar
ABREVIATURAS = {
    "sr", "sra", "srta", "sres", "dr", "dra", "lic", "ing", "prof", "profa", "mtro", "mtra", "arq", "av", "avda",
    "pág", "pag", "págs", "núm", "num", "nro", "ud", "uds", "vd", "vds", "dña", "sto", "sta", "etc", "pp", "cap",
    "vol", "ej", "aprox", "gral", "cía", "tel", "art", "fig", "dpto", "col", "mons", "pdta", "pdte",
}
_FIN = re.compile(r"[.!?…]+[»\"”’')\]]*(?=\s|$)")
_BLANCO = re.compile(r"\n[ \t]*\n")
_PALABRA = re.compile(r"\S+")


def _plegar(texto: str) -> tuple[str, list[int]]:
    """Texto sin espacios, comillas ni tildes, en minúsculas, y de qué posición del original viene cada letra."""
    letras, origen = [], []
    for i, c in enumerate(texto):
        if c.isspace() or c in COMILLAS:
            continue
        base = "".join(x for x in unicodedata.normalize("NFD", c.lower()) if not unicodedata.combining(x))
        for x in base:
            letras.append(x)
            origen.append(i)
    return "".join(letras), origen


def _suave(texto: str) -> str:
    """Texto con los espacios juntos y las comillas iguales, para desempatar entre tramos."""
    return " ".join("".join('"' if c in COMILLAS else c for c in texto).split())


def _clave(palabra: str) -> str:
    return "".join(c for c in _plegar(palabra)[0] if c.isalnum())


def _exactos(plegado: str, buscado: str) -> list[tuple[int, int]]:
    tramos, i = [], plegado.find(buscado)
    while i >= 0:
        tramos.append((i, i + len(buscado)))
        i = plegado.find(buscado, i + 1)
    return tramos


def _alineadas(claves: list[str], copiadas: list[str], desde: int) -> float:
    """Parte de las palabras copiadas que están en su sitio si lo copiado empieza en `desde` (barato, para podar)."""
    iguales = sum(1 for k, c in enumerate(copiadas) if 0 <= desde + k < len(claves) and claves[desde + k] == c)
    return iguales / len(copiadas)


def _pares(claves: list[str], copiadas: list[str]) -> set[tuple[int, int]]:
    """Tramos de palabras (primera, última) que empiezan o terminan donde calza lo copiado, con la mitad en su sitio."""
    n, total = len(copiadas), len(claves)
    inicios, finales = set(), set()
    for k in range(min(ANCLAS, n)):
        for i, clave in enumerate(claves):
            if clave and clave == copiadas[k]:
                inicios.add(i - k)
            if clave and clave == copiadas[n - 1 - k]:
                finales.add(i + k)
    inicios = {s for s in inicios if _alineadas(claves, copiadas, s) >= ALINEADAS}
    finales = {e for e in finales if _alineadas(claves, copiadas, e - n + 1) >= ALINEADAS}
    pares = set()
    for d in range(-VECINOS, VECINOS + 1):
        pares |= {(s, s + n - 1 + d) for s in inicios} | {(e - n + 1 + d, e) for e in finales}
    pares |= {(s, e) for s in inicios for e in finales if abs((e - s + 1) - n) <= max(VECINOS, n // 4)}
    return {(max(s, 0), min(e, total - 1)) for s, e in pares if min(e, total - 1) >= max(s, 0)}


def _parecidos(mensaje: str, plegado: str, origen: list[int], copiado: str, buscado: str) -> list[tuple[int, int]]:
    """Tramos de palabras del mensaje casi iguales a lo copiado, del más parecido al menos parecido."""
    palabras = list(_PALABRA.finditer(mensaje))
    claves = [_clave(p.group()) for p in palabras]
    copiadas = [_clave(p) for p in copiado.split()]
    comparar = difflib.SequenceMatcher(None, autojunk=False)
    comparar.set_seq2(buscado)
    hallados = []
    for s, e in _pares(claves, copiadas):
        a = bisect.bisect_left(origen, palabras[s].start())
        b = bisect.bisect_left(origen, palabras[e].end())
        comparar.set_seq1(plegado[a:b])
        if a < b and comparar.real_quick_ratio() >= UMBRAL and comparar.quick_ratio() >= UMBRAL:
            parecido = comparar.ratio()
            if parecido >= UMBRAL:
                hallados.append((parecido, a, b))
    mejor = max((p for p, _, _ in hallados), default=None)
    return [(a, b) for p, a, b in hallados if p == mejor]


def _al_original(mensaje: str, origen: list[int], tramo: tuple[int, int], copiado: str, exacto: bool) -> tuple[int, int]:
    """Del tramo plegado a las posiciones del mensaje; suma las comillas del borde solo si Luna también las copió."""
    inicio, fin = origen[tramo[0]], origen[tramo[1] - 1] + 1
    limpio = copiado.strip()
    if limpio[:1] in COMILLAS and inicio > 0 and mensaje[inicio - 1] in COMILLAS:
        inicio -= 1
    if limpio[-1:] in COMILLAS and fin < len(mensaje) and mensaje[fin] in COMILLAS:
        fin += 1
    if not exacto:
        while fin > inicio and mensaje[fin - 1] in ",;:" and not limpio.endswith(mensaje[fin - 1]):
            fin -= 1
    return inicio, fin


def ubicar(mensaje: str, copiado: str) -> dict | None:
    """{"texto": lo que escribió el alumno, "inicio": dónde empieza en el mensaje} o None si no está."""
    if not isinstance(mensaje, str) or not isinstance(copiado, str):
        return None
    plegado, origen = _plegar(mensaje)
    buscado = _plegar(copiado)[0]
    if not plegado or not buscado:
        return None
    tramos = _exactos(plegado, buscado)
    exacto = bool(tramos)
    if not exacto:
        tramos = _parecidos(mensaje, plegado, origen, copiado, buscado)
    if not tramos:
        return None
    suave = _suave(copiado)
    posibles = [_al_original(mensaje, origen, t, copiado, exacto) for t in tramos]
    inicio, fin = max(sorted(set(posibles)), key=lambda p: difflib.SequenceMatcher(
        None, _suave(mensaje[p[0]:p[1]]), suave, autojunk=False).ratio())
    return {"texto": mensaje[inicio:fin], "inicio": inicio}


def _corta(texto: str, final) -> bool:
    """¿El signo encontrado cierra la oración? No si sigue minúscula, ni tras una abreviatura o una inicial."""
    resto = texto[final.end():].lstrip()
    if resto and resto[0].islower():
        return False
    if final.group().rstrip(COMILLAS + ")]") != ".":
        return True
    previa = re.search(r"(\w+)$", texto[:final.start()])
    if not previa:
        return True
    palabra = previa.group(1)
    return not (palabra.lower() in ABREVIATURAS or (len(palabra) == 1 and palabra.isalpha()))


def oraciones(texto: str) -> list[dict]:
    """Oraciones del texto: [{"n", "texto", "inicio", "fin"}], con texto == texto_original[inicio:fin]."""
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
