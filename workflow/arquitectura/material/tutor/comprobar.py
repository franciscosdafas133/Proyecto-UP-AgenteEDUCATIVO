"""¿Lo que propone el alumno resuelve un punto? Contrato en PLAN/2-CONTRATOS.md (`comprobar_respuesta`).

Primero el código: lee la propuesta como el texto del trabajo con cambios y mira qué quedó en el lugar de cada error
(`inicio` y `fin`). Vale la palabra sola, un tramo o el texto entero, varios puntos a la vez u otro que el actual; si
no calza con el trabajo abierto, prueba los que están en pausa. Si el código no puede decidir (análisis, retos,
explicaciones, otra manera de corregir, una descripción), lee la IA con prompts/comparar.txt, una vez, sobre el punto
actual; ella juzga la razón aparte de la forma. Cuando decide el código no hay explicación y la razón es "ninguna".
No cuenta fallos ni ayudas (eso es de metodo.py). `resultado` es el del punto actual si está entre `puntos`.
"""
from __future__ import annotations

import difflib
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from tutor import mesa as M
from tutor import modelo

INSTRUCCIONES = (Path(__file__).resolve().parent / "prompts" / "comparar.txt").read_text(encoding="utf-8")
RESULTADOS = ("corrige", "encuentra", "parcial", "no", "no_responde")
RAZONES = ("correcta", "falsa", "ninguna")
NOMBRE = "[nombre]"      # un nombre propio que ocultó la página: vale por el nombre escrito, de hasta MAX_NOMBRE palabras
MAX_NOMBRE = 3
MAX_PIEZAS = 400         # una propuesta más larga no se lee pieza a pieza: la lee la IA
TOPE_LECTURAS = 6        # maneras de leer una misma propuesta que se guardan desde cada lugar
PARECIDO = 0.6           # una palabra así de parecida a la del error puede ser otra propuesta
CERCA = 6                # piezas alrededor del error que cuentan como su contexto
COMILLAS = "\"'`´“”„‟«»‘’‚‛‹›"
SEPARA = re.compile(r"[\n;,]+")   # una lista de propuestas: cada parte se lee por separado
ESQUEMA = {"type": "object", "additionalProperties": False, "required": ["resultado", "razon", "porque"],
           "properties": {"resultado": {"type": "string", "enum": list(RESULTADOS)},
                          "razon": {"type": "string", "enum": list(RAZONES)}, "porque": {"type": "string"}}}

_PIEZA = re.compile(r"\[nombre\]|[\w\u0300-\u036f]+|[^\w\s]", re.IGNORECASE)


def _plegar(texto: str) -> str:
    return "".join(x for x in unicodedata.normalize("NFD", texto.lower()) if not unicodedata.combining(x))


def _piezas(texto: str) -> list[tuple[str, int, int]]:
    """(pieza, inicio, fin) de cada palabra o signo, sin comillas. «[nombre]» es una sola pieza."""
    salida = []
    for m in _PIEZA.finditer(texto):
        if m.group() in COMILLAS:
            continue
        pieza = NOMBRE if m.group().lower() == NOMBRE else unicodedata.normalize("NFC", m.group())
        salida.append((pieza, m.start(), m.end()))
    return salida


def _solo(texto: str) -> list[str]:
    return [p for p, _, _ in _piezas(texto)]


def _es_palabra(pieza: str) -> bool:
    return pieza != NOMBRE and pieza[:1].isalnum()


def _mismo(a: str, b: str) -> bool:
    return _plegar(a) == _plegar(b)


def _exacto(mayus: bool):
    """Con tildes. Las mayúsculas solo cuentan si el punto es justamente de mayúsculas."""
    return (lambda a, b: a == b) if mayus else (lambda a, b: a.lower() == b.lower())


def _calzar(patron: list[str], r: list[str], j: int, igual) -> set[int]:
    """Dónde puede terminar `patron` en la propuesta si empieza en la pieza `j`."""
    finales = {j}
    for t in patron:
        siguen = set()
        for e in finales:
            if t == NOMBRE:   # el nombre oculto vale por «[nombre]» o por hasta MAX_NOMBRE palabras
                siguen |= {e + 1} if e < len(r) and r[e] == NOMBRE else \
                    {k for k in range(e + 1, min(len(r), e + MAX_NOMBRE) + 1) if all(map(_es_palabra, r[e:k]))}
            elif e < len(r) and igual(r[e], t):
                siguen.add(e + 1)
        finales = siguen
    return finales


def _hueco(texto: str, piezas: list, punto: dict) -> dict | None:
    """El lugar del punto en piezas del texto: lo que escribió (f) y lo que va (c). None si no se puede aplicar."""
    inicio, fin = punto["inicio"], punto["fin"]
    if punto["tipo"] == "respuesta" or not 0 <= inicio <= fin <= len(texto):
        return None
    tocadas = [k for k, (_, a, b) in enumerate(piezas) if (a < fin and b > inicio) or a < inicio < b]
    if tocadas:
        desde, hasta = tocadas[0], tocadas[-1] + 1
        lo, hi = min(inicio, piezas[desde][1]), max(fin, piezas[hasta - 1][2])
    else:
        desde = hasta = next((k for k, (_, a, _) in enumerate(piezas) if a >= inicio), len(piezas))
        lo, hi = inicio, fin
    f, c = _solo(texto[lo:hi]), _solo(texto[lo:inicio] + punto["correccion"] + texto[fin:hi])
    if f == c:
        return None   # la corrección no cambia ninguna pieza: el código no la puede ver
    return {"n": punto["n"], "abierto": punto["estado"] in M.ABIERTOS, "f": f, "c": c, "desde": desde,
            "hasta": hasta, "mayus": [x.lower() for x in f] == [x.lower() for x in c]}


def _elementos(trabajo: dict) -> list[dict]:
    """Las piezas del texto en orden: {"fija": pieza} o un hueco por punto. Un punto que pisa a otro se deja fuera."""
    texto, piezas = trabajo["texto"], _piezas(trabajo["texto"])
    huecos, ocupadas = {}, set()
    for punto in sorted(trabajo["puntos"], key=lambda p: (p["inicio"], p["fin"])):
        hueco = _hueco(texto, piezas, punto)
        if hueco is None or hueco["desde"] in huecos or ocupadas & set(range(hueco["desde"], hueco["hasta"])):
            continue
        huecos[hueco["desde"]] = hueco
        ocupadas |= set(range(hueco["desde"], hueco["hasta"]))
    elementos = []
    for k in range(len(piezas) + 1):
        elementos += [huecos[k]] if k in huecos else []
        elementos += [{"fija": piezas[k][0]}] if k < len(piezas) and k not in ocupadas else []
    return elementos


def _opciones(elem: dict, r: list[str], j: int) -> list[tuple[int, tuple | None]]:
    """(dónde sigue la propuesta, cómo se llenó el hueco) para este elemento. Un signo fijo puede faltar."""
    if "fija" in elem:
        t = elem["fija"]
        salida = [(e, None) for e in _calzar([t], r, j, _mismo)]
        return salida + ([(j, None)] if t != NOMBRE and not _es_palabra(t) else [])
    exacto, vistos, salida = _exacto(elem["mayus"]), set(), []
    for clase, patron, igual in (("c", elem["c"], exacto), ("f", elem["f"], exacto),
                                 ("casi", elem["c"], _mismo), ("casi", elem["f"], _mismo)):
        for e in sorted(_calzar(patron, r, j, igual) - vistos):
            vistos.add(e)
            salida.append((e, (elem["n"], clase, elem["abierto"])))
    return salida


def _lecturas(elementos: list[dict], r: list[str]) -> list[tuple[tuple, bool]]:
    """Cada manera de leer la propuesta como un tramo seguido del texto: (huecos llenos, ¿es solo un hueco?)."""
    @lru_cache(maxsize=None)
    def desde(i: int, j: int) -> tuple:
        if j == len(r):
            return ((),)
        if i == len(elementos):
            return ()
        salida = []
        for fin, lleno in _opciones(elementos[i], r, j):
            salida += [((lleno,) if lleno else ()) + resto for resto in desde(i + 1, fin)]
        return tuple(salida[:TOPE_LECTURAS])

    lecturas = []
    for i, elem in enumerate(elementos):
        for fin, lleno in _opciones(elem, r, 0):
            if fin > 0:
                lecturas += [(((lleno,) if lleno else ()) + resto, bool(lleno) and fin == len(r))
                             for resto in desde(i + 1, fin)]
    return lecturas


def _veredicto(lectura: tuple, solo: bool, actual) -> dict | None:
    """{n: resultado} de los puntos abiertos que toca. Sin cambiar nada: nombró el error o repitió lo que escribió."""
    llenos = [(n, clase) for n, clase, abierto in lectura if abierto]
    if not llenos:
        return None
    cambiados = {n: "corrige" if clase == "c" else "no" for n, clase in llenos if clase != "f"}
    if cambiados:
        return cambiados
    tocados = [n for n, _ in llenos]
    return {actual if actual in tocados else tocados[0]: "encuentra" if solo else "no"}


def _decidir(elementos: list[dict], r: list[str], actual) -> dict | None:
    """El veredicto si las lecturas mejores dicen lo mismo; si no, None."""
    if not r or len(r) > MAX_PIEZAS:
        return None
    opciones = [v for v in (_veredicto(lectura, solo, actual) for lectura, solo in _lecturas(elementos, r)) if v]
    if not opciones:
        return None

    def puntaje(v: dict) -> tuple:   # si el texto se repite, gana la lectura del punto actual
        return sum(x == "corrige" for x in v.values()), actual in v, len(v)
    mejor = max(map(puntaje, opciones))
    mejores = [v for v in opciones if puntaje(v) == mejor]
    return mejores[0] if all(v == mejores[0] for v in mejores) else None


def _leer(elementos: list[dict], texto: str, actual) -> dict | None:
    """La propuesta tal cual o, si no calza, sin los signos de los bordes («comen.»)."""
    r = _solo(texto)
    bordes = [k for k, t in enumerate(r) if t == NOMBRE or _es_palabra(t)]
    recortada = r[bordes[0]:bordes[-1] + 1] if bordes else []
    return _decidir(elementos, r, actual) or (_decidir(elementos, recortada, actual) if recortada != r else None)


def _por_partes(elementos: list[dict], texto: str, actual) -> dict | None:
    """Una lista de propuestas («comen; baúl»): cada parte debe leerse sola y no contradecir a otra."""
    partes = [x for x in SEPARA.split(texto) if x.strip()]
    if len(partes) < 2:
        return None
    junto = {}
    for parte in partes:
        veredicto = _leer(elementos, parte, actual)
        if veredicto is None or any(junto.get(n, x) != x for n, x in veredicto.items()):
            return None
        junto.update(veredicto)
    return junto


def _nombra(elementos: list[dict], r: list[str]) -> dict | None:
    """Escribe lo que está mal, sin corregirlo, sin reescribir lo de alrededor y sin otra forma parecida: encuentra."""
    hallados = {}
    for k, e in enumerate(elementos):
        if not e.get("abierto") or not any(map(_es_palabra, e["f"])):
            continue
        exacto = _exacto(e["mayus"])
        dentro = sorted((j, fin) for j in range(len(r)) for fin in _calzar(e["f"], r, j, exacto))
        if not dentro or any(_calzar(e["c"], r, j, exacto) for j in range(len(r) + 1)):
            continue
        j, fin = dentro[0]
        resto = [_plegar(t) for i, t in enumerate(r) if not j <= i < fin and _es_palabra(t)]
        cerca = {_plegar(x["fija"]) for x in elementos[max(0, k - CERCA):k + CERCA + 1] if "fija" in x}
        error = [_plegar(t) for t in e["f"] + e["c"] if _es_palabra(t)]
        if any(t in cerca or any(difflib.SequenceMatcher(None, t, x).ratio() >= PARECIDO for x in error)
               for t in resto):
            continue
        hallados[e["n"]] = "encuentra"
    return hallados or None


def _respuesta_igual(trabajo: dict, texto: str) -> dict | None:
    """Un punto de respuesta (análisis) se resuelve por código solo si escribe la respuesta tal cual."""
    palabras = [_plegar(t) for t in _solo(texto) if _es_palabra(t)]
    iguales = {p["n"]: "corrige" for p in trabajo["puntos"] if p["tipo"] == "respuesta" and p["estado"] in M.ABIERTOS
               and palabras and palabras == [_plegar(t) for t in _solo(p["correccion"]) if _es_palabra(t)]}
    return iguales or None


def _por_codigo(trabajo: dict, texto: str, abierto: bool) -> dict | None:
    """{n: resultado} decidido por el código, o None. De un trabajo en pausa solo vale si corrige algo."""
    actual = next((p["n"] for p in trabajo["puntos"] if p["estado"] in M.ABIERTOS), None)
    veredicto = _respuesta_igual(trabajo, texto)
    if veredicto is None and trabajo["clase"] == "texto":
        elementos = _elementos(trabajo)
        if any(e.get("abierto") for e in elementos):
            veredicto = _leer(elementos, texto, actual) or _por_partes(elementos, texto, actual)
            if veredicto is None and abierto:
                veredicto = _nombra(elementos, _solo(texto))
    if veredicto and not abierto and "corrige" not in veredicto.values():
        return None
    return veredicto


def _salida(resultado: str, razon: str = "ninguna", puntos: list | None = None) -> dict:
    return {"resultado": resultado, "razon": razon, "puntos": puntos or []}


def _armar(trabajo: dict, veredicto: dict) -> dict:
    actual = next((p["n"] for p in trabajo["puntos"] if p["estado"] in M.ABIERTOS), None)
    puntos = [{"trabajo": trabajo["id"], "n": n, "resultado": veredicto[n]} for n in sorted(veredicto)]
    return _salida(veredicto.get(actual, puntos[0]["resultado"]), "ninguna", puntos)


def _datos(respuesta: str, trabajo: dict, punto: dict) -> str:
    partes = {"TRABAJO": {k: trabajo[k] for k in ("clase", "texto", "pregunta")},
              "PUNTO": {"tipo": punto["tipo"], "lugar": punto["fragmento"], "respuesta_correcta": punto["correccion"],
                        "regla": punto["cita"], "por_que": punto["por_que"]}, "MENSAJE": respuesta}
    return "\n\n".join(f"{k}:\n{json.dumps(v, ensure_ascii=False)}" for k, v in partes.items())


def _con_ia(respuesta: str, trabajo: dict, punto: dict) -> dict:
    try:
        leido = modelo.objeto(INSTRUCCIONES, [modelo.usuario(_datos(respuesta, trabajo, punto))], "comparar",
                              ESQUEMA, uso="revisar")
    except (modelo.SinTiempo, modelo.Limite, modelo.Caida):
        return _salida("no_se_pudo")
    resultado, razon = leido.get("resultado"), leido.get("razon")
    if resultado not in RESULTADOS or razon not in RAZONES:
        return _salida("no_se_pudo")
    puntos = [] if resultado == "no_responde" else [{"trabajo": trabajo["id"], "n": punto["n"], "resultado": resultado}]
    return _salida(resultado, razon, puntos)


def comprobar(respuesta, mesa) -> dict:
    """{"resultado", "razon", "puntos": [{"trabajo", "n", "resultado"}]} para `respuesta` (solo lo que propone).

    No cambia la mesa ni cuenta nada. Si decide el código, no llama a la IA; si hacía falta y falla, "no_se_pudo"."""
    m = M.guardar(mesa)
    if not isinstance(respuesta, str) or not respuesta.strip():
        return _salida("no_responde")
    trabajos = ([m["abierto"]] if m["abierto"] else []) + m["pausa"][::-1]
    for k, trabajo in enumerate(trabajos):
        veredicto = _por_codigo(trabajo, respuesta, abierto=k == 0 and m["abierto"] is not None)
        if veredicto:
            return _armar(trabajo, veredicto)
    actual = M.punto_actual(m)
    if actual is None:
        return _salida("no_responde")
    return _con_ia(respuesta, m["abierto"], actual)
