"""¿Lo que propone el alumno resuelve un punto? Contrato en PLAN/2-CONTRATOS.md (`comprobar_respuesta`).

El código decide solo cuando no hay duda: la propuesta es el texto del trabajo, igual letra por letra fuera del lugar
de cada error (`inicio` y `fin`; se toleran espacios, comillas, la mayúscula inicial y los signos de los bordes), y en
ese lugar escribió la corrección o la escribió con la tilde mal. Vale la palabra sola, un tramo o el texto entero,
varios puntos a la vez u otro que el actual; si no calza con el abierto, prueba los trabajos en pausa. Escribir solo
lo que está mal es `encuentra`. Todo lo demás (repetir su texto, otras palabras, análisis, retos, explicaciones) lo
lee la IA con prompts/comparar.txt, una vez, sobre el punto pendiente cuyo error se parece a lo que escribió, o el
actual; ella juzga la razón aparte de la forma. No cuenta fallos ni ayudas (eso es de metodo.py). Un reto se compara
con su clave (retos.py, por `reto_id`); si no se pudo buscar, "no_se_pudo".
"""
from __future__ import annotations

import difflib
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from tutor import mesa as M
from tutor import modelo, retos

INSTRUCCIONES = (Path(__file__).resolve().parent / "prompts" / "comparar.txt").read_text(encoding="utf-8")
RESULTADOS = ("corrige", "encuentra", "parcial", "no", "no_responde")
RAZONES = ("correcta", "falsa", "ninguna")
NOMBRE = "[nombre]"      # un nombre propio que ocultó la página: vale por una palabra, en mayúscula o minúscula
MAX_PIEZAS = 400         # una propuesta más larga no se lee pieza a pieza: la lee la IA
TOPE_LECTURAS = 6        # maneras de leer una misma propuesta que se guardan desde cada lugar
PARECIDO = 0.6           # una palabra así de parecida a la de un error dice que habla de ese lugar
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


def _exacto(mayus: bool):
    """Letra por letra, con tildes. La primera letra puede cambiar de mayúscula, salvo en un punto de mayúsculas."""
    return lambda a, b, primera: a == b or (primera and not mayus and a[:1].lower() + a[1:] == b[:1].lower() + b[1:])


def _casi(mayus: bool):
    """Las mismas letras con otra tilde: «bául» por «baúl»."""
    return lambda a, b, primera: _plegar(a) == _plegar(b) and (a != b if mayus else a.lower() != b.lower())


def _sin_mayus(a: str, b: str, primera: bool) -> bool:
    return a.lower() == b.lower()


def _calzar(patron: list[str], r: list[str], j: int, igual, vistas=frozenset()) -> set[int]:
    """Dónde puede terminar `patron` en la propuesta si empieza en la pieza `j`. `vistas`: palabras del texto."""
    finales = {j}
    for t in patron:
        siguen = set()
        for e in finales:
            if t == NOMBRE:   # el nombre oculto vale por «[nombre]» o por una palabra que no está a la vista
                nombre = e < len(r) and (r[e] == NOMBRE or _es_palabra(r[e]) and _plegar(r[e]) not in vistas)
                siguen |= {e + 1} if nombre else set()
            elif e < len(r) and igual(r[e], t, e == 0):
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
    elementos, vistas = [], frozenset(_plegar(p) for p, _, _ in piezas if _es_palabra(p))
    for k in range(len(piezas) + 1):
        elementos += [huecos[k]] if k in huecos else []
        elementos += [{"fija": piezas[k][0]}] if k < len(piezas) and k not in ocupadas else []
    return [{**e, "vistas": vistas} for e in elementos]


def _opciones(elem: dict, r: list[str], j: int) -> list[tuple[int, tuple | None]]:
    """(dónde sigue la propuesta, cómo se llenó el hueco) para este elemento."""
    if "fija" in elem:
        return [(e, None) for e in _calzar([elem["fija"]], r, j, _exacto(False), elem["vistas"])]
    exacto, casi, vistos, salida = _exacto(elem["mayus"]), _casi(elem["mayus"]), set(), []
    for clase, patron, igual in (("c", elem["c"], exacto), ("f", elem["f"], exacto), ("duda", None, None),
                                 ("casi", elem["c"], casi), ("casi", elem["f"], casi)):
        if clase == "duda":   # solo cambió una mayúscula («LLEGÓ»): no se sabe, no es tilde mal puesta
            vistos |= set() if elem["mayus"] else set().union(*(_calzar(p, r, j, _sin_mayus, elem["vistas"])
                                                                 for p in (elem["c"], elem["f"])))
            continue
        for e in sorted(_calzar(patron, r, j, igual, elem["vistas"]) - vistos):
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


def _veredicto(lectura: tuple, solo: bool) -> dict | None:
    """{n: resultado} de los puntos abiertos que toca. Solo lo que está mal, tal cual: lo nombró. Repetir más: duda."""
    llenos = [(n, clase) for n, clase, abierto in lectura if abierto]
    if not llenos:
        return None
    cambiados = {n: "corrige" if clase == "c" else "no" for n, clase in llenos if clase != "f"}
    if cambiados:
        return cambiados
    return {llenos[0][0]: "encuentra"} if solo else None


def _decidir(elementos: list[dict], r: list[str], actual, solo_huecos: bool = False) -> dict | None:
    """El veredicto si las lecturas mejores dicen lo mismo; si no, None. `solo_huecos`: sin nada del texto alrededor."""
    if not r or len(r) > MAX_PIEZAS:
        return None
    lecturas = [(lectura, solo) for lectura, solo in _lecturas(elementos, r) if solo or not solo_huecos]
    opciones = [v for v in (_veredicto(lectura, solo) for lectura, solo in lecturas) if v]
    if not opciones:
        return None

    def puntaje(v: dict) -> tuple:   # si el texto se repite, gana la lectura del punto actual
        return sum(x == "corrige" for x in v.values()), actual in v, len(v)
    mejor = max(map(puntaje, opciones))
    mejores = [v for v in opciones if puntaje(v) == mejor]
    return mejores[0] if all(v == mejores[0] for v in mejores) else None


def _leer(elementos: list[dict], texto: str, actual, solo_huecos: bool = False) -> dict | None:
    """La propuesta tal cual o, si no calza, sin los signos de los bordes («comen.»)."""
    r = _solo(texto)
    bordes = [k for k, t in enumerate(r) if t == NOMBRE or _es_palabra(t)]
    recortada = r[bordes[0]:bordes[-1] + 1] if bordes else []
    return _decidir(elementos, r, actual, solo_huecos) or \
        (_decidir(elementos, recortada, actual, solo_huecos) if recortada != r else None)


def _por_partes(elementos: list[dict], texto: str, actual) -> dict | None:
    """Una lista de palabras corregidas («comen, baúl»): cada parte es solo un lugar de error y no contradice a otra.

    Una parte con texto de alrededor no vale: «Ellos comen pan, El baúl» cambió un punto por una coma."""
    partes = [x for x in SEPARA.split(texto) if x.strip()]
    if len(partes) < 2:
        return None
    junto = {}
    for parte in partes:
        veredicto = _leer(elementos, parte, actual, solo_huecos=True)
        if veredicto is None or any(junto.get(n, x) != x for n, x in veredicto.items()):
            return None
        junto.update(veredicto)
    return junto


def _respuesta_igual(trabajo: dict, texto: str) -> dict | None:
    """Un punto de respuesta (análisis) se resuelve por código solo si escribe la respuesta tal cual."""
    palabras = [_plegar(t) for t in _solo(texto) if _es_palabra(t)]
    iguales = {p["n"]: "corrige" for p in trabajo["puntos"] if p["tipo"] == "respuesta" and p["estado"] in M.ABIERTOS
               and palabras and palabras == [_plegar(t) for t in _solo(p["correccion"]) if _es_palabra(t)]}
    return iguales or None


def _por_codigo(trabajo: dict, texto: str, abierto: bool) -> dict | None:
    """{n: resultado} decidido por el código, o None. De un trabajo en pausa solo vale si corrige algo."""
    actual = next((p["n"] for p in trabajo["puntos"] if p["estado"] in M.ABIERTOS), None)
    # Un reto se compara con su clave, que se busca por reto_id: sin plegar tildes ni signos, que pueden ser lo pedido.
    veredicto = retos.por_codigo(trabajo, texto) if trabajo["clase"] == "reto" else _respuesta_igual(trabajo, texto)
    if veredicto is None and trabajo["clase"] == "texto":
        elementos = _elementos(trabajo)
        if any(e.get("abierto") for e in elementos):
            veredicto = _leer(elementos, texto, actual) or _por_partes(elementos, texto, actual)
    if veredicto and not abierto and "corrige" not in veredicto.values():
        return None
    return veredicto


def _salida(resultado: str, razon: str = "ninguna", puntos: list | None = None) -> dict:
    return {"resultado": resultado, "razon": razon, "puntos": puntos or []}


def _armar(trabajo: dict, veredicto: dict) -> dict:
    actual = next((p["n"] for p in trabajo["puntos"] if p["estado"] in M.ABIERTOS), None)
    puntos = [{"trabajo": trabajo["id"], "n": n, "resultado": veredicto[n]} for n in sorted(veredicto)]
    return _salida(veredicto.get(actual, puntos[0]["resultado"]), "ninguna", puntos)


def _mas_probable(trabajo: dict, respuesta: str) -> dict:
    """El punto pendiente cuyo error o corrección se parece más a una palabra que escribió; si ninguno, el actual."""
    pendientes = [p for p in trabajo["puntos"] if p["estado"] in M.ABIERTOS]
    palabras = [_plegar(t) for t in _solo(respuesta) if _es_palabra(t)]

    def parecido(p: dict) -> float:
        del_lugar = [_plegar(t) for t in _solo(p["fragmento"] + " " + p["correccion"]) if _es_palabra(t)]
        return max((difflib.SequenceMatcher(None, a, b).ratio() for a in palabras for b in del_lugar), default=0.0)
    mejor = max(pendientes, key=parecido)   # en empate, el primero: el actual
    return mejor if trabajo["clase"] == "texto" and parecido(mejor) >= PARECIDO else pendientes[0]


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
    if M.punto_actual(m) is None:
        return _salida("no_responde")
    if m["abierto"]["clase"] == "reto" and not M.punto_actual(m)["correccion"]:
        return _salida("no_se_pudo")   # la clave del reto no se pudo buscar: no se compara a ciegas
    punto = _mas_probable(m["abierto"], respuesta)
    if punto["tipo"] == "respuesta" and not punto["correccion"].strip():
        return _salida("no_se_pudo")   # análisis sin respuesta comprobada (tarea 18): nadie sabe si acierta
    return _con_ia(respuesta, m["abierto"], punto)
