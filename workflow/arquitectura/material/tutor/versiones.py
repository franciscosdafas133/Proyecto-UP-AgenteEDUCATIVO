"""Versiones de un mismo texto (tarea 16): ¿es el texto de un trabajo, escrito de nuevo?, ¿qué oraciones cambiaron?, y
cómo quedan sus puntos. Solo código, sin IA: la IA revisa después solo las oraciones que cambiaron.

Va aparte de revisar.py para que ningún archivo pase de 300 líneas; revisar.py expone `comparar_versiones`.

Regla de parecido (general: no mira frases ni temas, solo cuánto se conserva):
- Dos oraciones son la misma si coinciden en al menos PARECIDA (70 %) de sus letras, sin tildes, mayúsculas ni espacios
  repetidos. Corregir una tilde, una coma o una concordancia toca pocas letras (más del 90 % sigue igual); otra oración,
  aunque hable de lo mismo, queda cerca de la mitad o menos.
- Las oraciones se alinean en orden, con la mayor cantidad de pares. El texto es el mismo si se alinean al menos MISMA
  (la mitad) de las oraciones del más largo de los dos: una versión nueva conserva la mayoría de sus oraciones, y con
  menos de la mitad es otro texto que comparte alguna oración.
- Unir o partir oraciones baja la alineación: por eso, antes que nada, es el mismo texto entero si se parece en
  revisar.UMBRAL (85 %), el mismo parecido con que se ubica lo que copia Luna.
- Si no, y todas las oraciones enviadas se alinean pero son menos que las del trabajo, es una parte del trabajo: la
  versión nueva es el trabajo con esas oraciones cambiadas. Lo que no mandó queda como estaba (nada se da por resuelto
  por faltar).

Lo que rodea al texto en el chat (`recortar`): si el texto anterior calza justo desde el inicio (o hasta el final) de
lo copiado, las palabras que sobran antes (o después) no son del texto. Así un pedido pegado a la primera oración
(«listo profe aca va de nuevo: El sábado…») no se revisa como si fuera del alumno. Un signo solo sí cuenta.

Los puntos (`rehacer`): uno cuya oración no cambió, o cuyo lugar no se tocó, sigue igual, con sus cuentas. Uno cuyo
lugar cambió queda resuelto si ahí está su corrección o si la revisión de su oración, segura, ya no lo ve; si la
revisión lo ve de nuevo en ese lugar es el mismo punto (con sus cuentas; si cambió lo que estaba mal y sigue mal, es un
fallo). Lo que la revisión vea fuera de los puntos de antes es un punto nuevo.
"""
from __future__ import annotations

import difflib
import re
import unicodedata

PARECIDA = 0.7          # parte de las letras que deben coincidir para que dos oraciones sean la misma
MISMA = 0.5             # parte de las oraciones (del texto más largo) que deben alinearse
TOPE_ORACIONES = 200    # con más, solo se mira el parecido del texto entero
SEPARA = "\n\n"         # entre las oraciones que cambiaron, al revisarlas juntas: siempre corta la oración
ABIERTOS = ("pendiente", "encontrado")


def _plano(texto: str) -> str:
    sin = "".join(x for x in unicodedata.normalize("NFD", texto.lower()) if not unicodedata.combining(x))
    return " ".join(sin.split())


def _parecido(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, _plano(a), _plano(b), autojunk=False).ratio()


def alinear(viejas: list[str], nuevas: list[str]) -> list[tuple[int, int]]:
    """Pares (i, j) en orden: la mayor cantidad de oraciones parecidas; si empatan, las más parecidas."""
    n, m = len(viejas), len(nuevas)
    parecido = [[_parecido(a, b) for b in nuevas] for a in viejas]
    mejor = [[(0, 0.0)] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            con = (mejor[i + 1][j + 1][0] + 1, mejor[i + 1][j + 1][1] + parecido[i][j])
            mejor[i][j] = max(mejor[i + 1][j], mejor[i][j + 1], con if parecido[i][j] >= PARECIDA else (0, 0.0))
    pares, i, j = [], 0, 0
    while i < n and j < m:
        con = (mejor[i + 1][j + 1][0] + 1, mejor[i + 1][j + 1][1] + parecido[i][j])
        if parecido[i][j] >= PARECIDA and mejor[i][j] == con:
            pares.append((i, j))
            i, j = i + 1, j + 1
        elif mejor[i][j] == mejor[i + 1][j]:
            i += 1
        else:
            j += 1
    return pares


_PIEZA = re.compile(r"[\w\u0300-\u036f]+|[^\w\s]")


def recortar(anterior: str, nueva: str) -> str:
    """`nueva` sin las palabras que sobran en sus bordes: si el texto anterior empieza (o termina) justo donde calza, lo
    que va antes (o después) y tiene alguna palabra no es del texto, es lo que lo rodea en el chat («listo profe…»).
    Un signo solo sí es del texto (un punto final que agregó), y un borde que cambió no se toca."""
    viejas = [_plano(m.group()) for m in _PIEZA.finditer(anterior)]
    nuevas = list(_PIEZA.finditer(nueva))
    bloques = difflib.SequenceMatcher(None, viejas, [_plano(m.group()) for m in nuevas],
                                      autojunk=False).get_matching_blocks()[:-1]
    if not bloques:
        return nueva
    palabra = lambda piezas: any(m.group()[:1].isalnum() for m in piezas)  # noqa: E731
    desde, hasta = 0, len(nueva)
    a, b, _ = bloques[0]
    if a == 0 and b > 0 and palabra(nuevas[:b]):
        desde = nuevas[b].start()
    a, b, largo = bloques[-1]
    if a + largo == len(viejas) and b + largo < len(nuevas) and palabra(nuevas[b + largo:]):
        hasta = nuevas[b + largo - 1].end()
    return nueva[desde:hasta]


def _empalmar(anterior: str, viejas: list[dict], nuevas: list[dict], pares: list) -> str:
    """El trabajo con cada oración enviada en el lugar de la suya, sin lo que la rodea en el chat."""
    texto = anterior
    for i, j in sorted(pares, reverse=True):
        texto = texto[:viejas[i]["inicio"]] + recortar(viejas[i]["texto"], nuevas[j]["texto"]) + texto[viejas[i]["fin"]:]
    return texto


def comparar_versiones(anterior: str, nueva: str) -> dict | None:
    """None si `nueva` es otro texto. Si es el mismo: {"texto": la versión completa, "parte": si llegó solo una parte,
    "oraciones": [{"n", "texto", "inicio", "fin", "antes": la oración de `anterior` con que se alinea o None, "cambio":
    si no está tal cual}]}. Lo que rodea al texto en el chat no entra (`recortar`)."""
    from tutor.revisar import UMBRAL, oraciones   # revisar.py importa este módulo al final
    if not isinstance(anterior, str) or not isinstance(nueva, str):
        return None
    nueva = recortar(anterior, nueva)
    viejas, nuevas = oraciones(anterior), oraciones(nueva)
    if not viejas or not nuevas:
        return None
    pocas = len(viejas) <= TOPE_ORACIONES and len(nuevas) <= TOPE_ORACIONES
    pares = alinear([o["texto"] for o in viejas], [o["texto"] for o in nuevas]) if pocas else []
    parte = False
    if _parecido(anterior, nueva) >= UMBRAL:
        completo = nueva
    elif pares and len(pares) == len(nuevas) < len(viejas):
        completo, parte = _empalmar(anterior, viejas, nuevas, pares), True
    elif len(pares) >= MISMA * max(len(viejas), len(nuevas)):
        completo = nueva
    else:
        return None
    finales = oraciones(completo)
    pocas = len(finales) <= TOPE_ORACIONES
    con = dict((j, i) for i, j in alinear([o["texto"] for o in viejas], [o["texto"] for o in finales])) if pocas else {}
    salida = []
    for j, o in enumerate(finales):
        antes = viejas[con[j]] if j in con else None
        salida.append({**o, "antes": antes, "cambio": antes is None or antes["texto"] != o["texto"]})
    return {"texto": completo, "parte": parte, "oraciones": salida}


# --- Revisar solo lo que cambió ---------------------------------------------------------------------------------

def juntar(cambiadas: list[dict]) -> tuple[str, list[int]]:
    """Las oraciones que cambiaron, en un solo texto para una sola revisión, y dónde empieza cada una en él."""
    junto, desde = "", []
    for o in cambiadas:
        junto += SEPARA if junto else ""
        desde.append(len(junto))
        junto += o["texto"]
    return junto, desde


def a_la_version(puntos: list[dict], cambiadas: list[dict], desde: list[int], completo: str) -> tuple[list, bool]:
    """Los puntos hallados en `juntar`, con su lugar en la versión completa. (puntos, si alguno no calzó)."""
    salida, perdido = [], False
    for p in puntos:
        k = next((k for k in range(len(cambiadas)) if desde[k] <= p["inicio"] and
                  p["fin"] <= desde[k] + len(cambiadas[k]["texto"])), None)
        if k is None:
            perdido = True
            continue
        inicio = cambiadas[k]["inicio"] + p["inicio"] - desde[k]
        fin = inicio + p["fin"] - p["inicio"]
        if completo[inicio:fin] != p["fragmento"]:
            perdido = True
            continue
        salida.append({**p, "inicio": inicio, "fin": fin})
    return salida, perdido


# --- Los puntos en la versión nueva -----------------------------------------------------------------------------

def _pisa(a: tuple[int, int], b: tuple[int, int]) -> bool:
    return a[0] < b[1] and b[0] < a[1] or a == b


def _lugar(vieja: dict, nueva: dict, p: dict) -> tuple[bool, int, int]:
    """(¿se tocó?, inicio, fin) del punto en la oración nueva. Un cambio pegado a su borde también lo toca."""
    i, f = p["inicio"] - vieja["inicio"], p["fin"] - vieja["inicio"]
    cambios = difflib.SequenceMatcher(None, vieja["texto"], nueva["texto"], autojunk=False).get_opcodes()
    if not any(t != "equal" and i1 <= f and i2 >= i for t, i1, i2, _, _ in cambios):
        corre = next((j1 - i1 for t, i1, i2, j1, _ in cambios if t == "equal" and i1 <= i < i2), None)
        if corre is not None:
            return False, nueva["inicio"] + i + corre, nueva["inicio"] + f + corre
    a = next(((j1 if t != "equal" else j1 + i - i1) for t, i1, i2, j1, _ in cambios
              if (t == "insert" and i1 == i) or i1 <= i < i2), len(nueva["texto"]))
    b = a
    for t, i1, i2, j1, j2 in cambios:
        if t == "insert" and i1 == f:
            b = j2
        elif i1 < f <= i2:
            b = j1 + f - i1 if t == "equal" else j2
    return True, nueva["inicio"] + a, nueva["inicio"] + max(a, b)


def _donde(p: dict, viejas: list[dict], version: dict, completo: str) -> tuple[str, int, int] | None:
    """("igual", inicio, fin) si su lugar no se tocó; ("tocado", inicio, fin) si cambió; None si su oración ya no está
    y su error no aparece en lo que cambió."""
    vieja = next((o for o in viejas if o["inicio"] <= p["inicio"] < max(o["fin"], o["inicio"] + 1)), None)
    nueva = next((o for o in version["oraciones"] if vieja and o["antes"] and o["antes"]["n"] == vieja["n"]), None)
    if nueva is not None:
        tocado, inicio, fin = _lugar(vieja, nueva, p)
        return ("tocado" if tocado else "igual"), inicio, fin
    for o in (o for o in version["oraciones"] if o["cambio"]):   # oraciones unidas o partidas
        if p["fragmento"] and o["texto"].count(p["fragmento"]) == 1:
            inicio = o["inicio"] + o["texto"].index(p["fragmento"])
            return "tocado", inicio, inicio + len(p["fragmento"])
    return None


def _seguir(p: dict, donde, nuevos: list[dict], completo: str, segura: bool) -> tuple[dict, str | None]:
    """El punto en la versión nueva y su suceso ("corrige", "no" o None). Quita de `nuevos` lo que ya es este punto."""
    if donde and donde[0] == "igual":
        nuevos[:] = [x for x in nuevos if not _pisa((x["inicio"], x["fin"]), donde[1:])]   # lo vio otra vez
        return {**p, "inicio": donde[1], "fin": donde[2]}, None
    lugar = donde[1:] if donde else None
    igual = next((x for x in nuevos if lugar and x["tipo"] == p["tipo"] and _pisa((x["inicio"], x["fin"]), lugar)),
                 None)
    ahora = completo[lugar[0]:lugar[1]] if lugar else ""
    if igual is not None and p["estado"] in ABIERTOS:
        nuevos.remove(igual)   # sigue ahí: el mismo punto, con sus cuentas
        cambio = igual["fragmento"] != p["fragmento"]   # cambió lo que estaba mal, y sigue mal: un fallo
        return {**igual, **{k: p[k] for k in ("n", "estado", "ayudas", "fallos")}}, "no" if cambio else None
    if igual is None and lugar and ahora.strip() != p["correccion"].strip() and not segura:
        return {**p, "inicio": lugar[0], "fin": lugar[1], "fragmento": ahora}, None   # la revisión dudó: sigue
    inicio, fin = lugar or (0, 0)
    # Ahí ya no hay nada que corregir. Un punto cerrado que se escribió mal otra vez queda cerrado: el nuevo se agrega.
    cerrado = {**p, "inicio": inicio, "fin": fin, "correccion": ahora}
    return cerrado, "corrige" if igual is None and p["estado"] != "resuelto" else None


def rehacer(trabajo: dict, version: dict, nuevos: list[dict], segura: bool) -> dict:
    """{"trabajo": con el texto y los puntos de la versión, "sucesos": [(n, "corrige" o "no")], "corrigio": [...]}.

    `nuevos`: lo que vio la revisión de las oraciones que cambiaron, ya en la versión. `segura`: esa revisión respondió
    sin dudas (si dudó, un punto tocado que no tiene su corrección queda como estaba). Los sucesos los cuenta
    metodo.py; `corrigio` dice, de cada punto corregido, su tipo, lo que estaba y lo que escribió ahora."""
    from tutor.revisar import oraciones
    completo, viejas, nuevos = version["texto"], oraciones(trabajo["texto"]), list(nuevos)
    quedan, sucesos, corrigio = [], [], []
    for p in trabajo["puntos"]:
        punto, suceso = _seguir(p, _donde(p, viejas, version, completo), nuevos, completo, segura)
        quedan.append(punto)
        if suceso:
            sucesos.append((p["n"], suceso))
        if suceso == "corrige":
            corrigio.append({"inicio": punto["inicio"], "fin": punto["fin"], "tipo": p["tipo"], "antes": p["fragmento"],
                             "ahora": punto["correccion"]})
    siguiente = max([p["n"] for p in quedan] + [0]) + 1
    for k, x in enumerate(nuevos):
        quedan.append({**x, "n": siguiente + k, "estado": "pendiente", "ayudas": 0, "fallos": 0})
    quedan.sort(key=lambda p: (p["inicio"], p["fin"], p["n"]))
    corrigio.sort(key=lambda c: (c["inicio"], c["fin"]))
    return {"trabajo": {**trabajo, "texto": completo, "puntos": quedan}, "sucesos": sucesos, "corrigio": corrigio}
