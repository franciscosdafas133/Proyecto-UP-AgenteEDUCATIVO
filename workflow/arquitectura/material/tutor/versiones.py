"""Versiones de un mismo texto (tarea 16): ¿es el texto de un trabajo, escrito de nuevo?, ¿qué oraciones cambiaron?, y
cómo quedan sus puntos. Solo código, sin IA: la IA revisa después solo las oraciones que cambiaron.

Va aparte de revisar.py para que ningún archivo pase de 300 líneas; revisar.py expone `comparar_versiones`.

Regla de parecido (general: no mira frases ni temas, solo cuánto se conserva):
- Dos oraciones son la misma si coinciden en al menos PARECIDA (70 %) de sus letras, sin tildes, mayúsculas ni espacios
  repetidos. Corregir una tilde, una coma o una concordancia toca pocas letras (más del 90 % sigue igual); otra oración,
  aunque hable de lo mismo, queda cerca de la mitad o menos.
- Las oraciones se alinean en orden, con la mayor cantidad de pares. Es el mismo texto si se alinean al menos MISMA
  (2/3) de las oraciones del texto ANTERIOR: la versión nueva conserva casi todo lo que había (puede agregar
  oraciones). Con dos oraciones hacen falta las dos: compartir una sola es otro texto (revisión R1). Una oración suelta
  de un párrafo es otro texto, o una respuesta para comprobar_respuesta.
- Unir o partir oraciones baja la alineación: por eso también es el mismo texto si el texto entero se parece en
  revisar.UMBRAL (85 %), el mismo parecido con que se ubica lo que copia Luna.

Lo que sobra en los bordes (`bordes`): si el texto anterior calza justo desde el inicio (o hasta el final) de lo
copiado, y antes (o después) queda un tramo con palabras que no corresponde a nada del texto anterior, la versión no se
usa todavía: `sobra` lo nombra y herramientas_texto le pide a Luna que copie solo el texto del estudiante. Si Luna lo
manda igual otra vez en ese turno, el tramo es del texto (decide ella). El código no adivina qué es charla.

Los puntos (`rehacer`): uno cuya oración no cambió, o cuyo lugar no se tocó, sigue igual, con sus cuentas. Uno cuyo
lugar cambió queda resuelto si ahí está su corrección (lugares.py: alineado con el texto anterior, aunque la revisión
dude o sobre un signo al lado) y sigue abierto si ahí sigue el error (aunque la revisión no lo vea). Si no se sabe qué
hay en su lugar, queda resuelto si la revisión de su oración ya no lo ve y no dudó (hoy la
revisión no dice dónde dudó: cualquier duda lo deja abierto). Uno cuya oración desapareció queda resuelto en silencio:
no va en `corrigio` ni cuenta como acierto; si la
revisión lo ve de nuevo en ese lugar es el mismo punto (con sus cuentas; si cambió lo que estaba mal y sigue mal, es un
fallo). Lo que la revisión vea fuera de los puntos de antes es un punto nuevo.
"""
from __future__ import annotations

import difflib
import re
import unicodedata

PARECIDA = 0.7          # parte de las letras que deben coincidir para que dos oraciones sean la misma
MISMA = 2 / 3           # parte de las oraciones del texto anterior que deben alinearse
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


def bordes(anterior: str, nueva: str) -> tuple[int, int]:
    """(desde, hasta) de `nueva` sin los tramos con palabras que sobran en sus bordes (ver arriba). Un signo solo, como
    un punto final agregado, no sobra; un borde que cambió (el texto anterior no calza justo ahí) tampoco."""
    viejas = [_plano(m.group()) for m in _PIEZA.finditer(anterior)]
    nuevas = list(_PIEZA.finditer(nueva))
    bloques = difflib.SequenceMatcher(None, viejas, [_plano(m.group()) for m in nuevas],
                                      autojunk=False).get_matching_blocks()[:-1]
    desde, hasta = 0, len(nueva)
    if not bloques:
        return desde, hasta
    palabra = lambda piezas: any(m.group()[:1].isalnum() for m in piezas)  # noqa: E731
    a, b, _ = bloques[0]
    if a == 0 and b > 0 and palabra(nuevas[:b]):
        desde = nuevas[b].start()
    a, b, largo = bloques[-1]
    if a + largo == len(viejas) and b + largo < len(nuevas) and palabra(nuevas[b + largo:]):
        hasta = nuevas[b + largo - 1].end()
    return desde, hasta


def comparar_versiones(anterior: str, nueva: str, con_bordes: bool = False) -> dict | None:
    """None si `nueva` es otro texto. Si es el mismo: {"texto": la versión, "sobra": [tramos de los bordes que no son
    del texto anterior; si hay, la versión no se usa], "oraciones": [{"n", "texto", "inicio", "fin", "antes": la
    oración de `anterior` con que se alinea o None, "cambio": si no está tal cual}]}. `con_bordes`: Luna ya confirmó
    los tramos de los bordes, son parte del texto."""
    from tutor.revisar import UMBRAL, oraciones   # revisar.py importa este módulo al final
    if not isinstance(anterior, str) or not isinstance(nueva, str):
        return None
    desde, hasta = (0, len(nueva)) if con_bordes else bordes(anterior, nueva)
    sobra = [t.strip() for t in (nueva[:desde], nueva[hasta:]) if t.strip()]
    nueva = nueva[desde:hasta]
    viejas, nuevas = oraciones(anterior), oraciones(nueva)
    if not viejas or not nuevas:
        return None
    pocas = len(viejas) <= TOPE_ORACIONES and len(nuevas) <= TOPE_ORACIONES
    pares = alinear([o["texto"] for o in viejas], [o["texto"] for o in nuevas]) if pocas else []
    if _parecido(anterior, nueva) < UMBRAL and len(pares) < MISMA * len(viejas):
        return None
    con = {j: i for i, j in pares}
    salida = []
    for j, o in enumerate(nuevas):
        antes = viejas[con[j]] if j in con else None
        salida.append({**o, "antes": antes, "cambio": antes is None or antes["texto"] != o["texto"]})
    return {"texto": nueva, "sobra": sobra, "oraciones": salida}


def dentro(anterior: str, fragmento: str) -> list[tuple[int, int]]:
    """(inicio, fin) en `anterior` de cada aparición de `fragmento` tal cual (las mismas piezas, con tildes y signos;
    sin mayúsculas ni espacios), si es solo una parte de él."""
    viejas = [(unicodedata.normalize("NFC", m.group()).lower(), m.start(), m.end()) for m in _PIEZA.finditer(anterior)]
    nuevas = [unicodedata.normalize("NFC", m.group()).lower() for m in _PIEZA.finditer(fragmento)]
    claves, n = [v[0] for v in viejas], len(nuevas)
    if not n or n >= len(viejas):
        return []
    return [(viejas[k][1], viejas[k + n - 1][2]) for k in range(len(viejas) - n + 1) if claves[k:k + n] == nuevas]


def pregunta_por(anterior: str, fragmento: str, lugar: tuple[int, int]) -> bool:
    """¿`fragmento`, que está en `lugar` de `anterior`, pregunta por lo ya revisado? Sí si es una palabra o se parece
    (PARECIDA) a las oraciones de `anterior` que toca. Varias palabras poco parecidas a ellas son otro texto: «El
    examen fue dificil.» dentro de la oración «El examen fue dificil. y bueno la otra…» (ante minúscula no se corta)."""
    from tutor.revisar import oraciones   # revisar.py importa este módulo al final
    if sum(m.group()[:1].isalnum() for m in _PIEZA.finditer(fragmento)) <= 1:
        return True
    tocadas = [o for o in oraciones(anterior) if o["inicio"] < lugar[1] and lugar[0] < o["fin"]]
    return bool(tocadas) and _parecido(anterior[tocadas[0]["inicio"]:tocadas[-1]["fin"]], fragmento) >= PARECIDA


def reescrita(anterior: str, fragmento: str, con_bordes: bool = False) -> dict | None:
    """Si `fragmento` son algunas oraciones seguidas de `anterior` (no todas) escritas de nuevo, con la misma regla de
    parecido: {"texto": `anterior` con esas oraciones reemplazadas, "sobra": [tramos de los bordes que no son de esas
    oraciones]}. None si no lo es o si no cambió nada. Así una oración del párrafo, corregida, es una versión nueva del
    párrafo y no otro texto (arreglo de fondo: su punto quedaba pendiente)."""
    from tutor.revisar import oraciones   # revisar.py importa este módulo al final
    viejas, nuevas = oraciones(anterior), oraciones(fragmento)
    if not nuevas or len(nuevas) >= len(viejas) or len(viejas) > TOPE_ORACIONES:
        return None
    pares = alinear([o["texto"] for o in viejas], [o["texto"] for o in nuevas])
    if len(pares) != len(nuevas) or any(b[0] != a[0] + 1 for a, b in zip(pares, pares[1:])):
        return None
    desde, hasta = viejas[pares[0][0]]["inicio"], viejas[pares[-1][0]]["fin"]
    a, b = (0, len(fragmento)) if con_bordes else bordes(anterior[desde:hasta], fragmento)
    texto = anterior[:desde] + fragmento[a:b].strip() + anterior[hasta:]
    sobra = [t.strip() for t in (fragmento[:a], fragmento[b:]) if t.strip()]
    return {"texto": texto, "sobra": sobra} if texto != anterior else None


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


def _seguir(p: dict, donde, nuevos: list[dict], completo: str, segura: bool, visto=None) -> tuple[dict, str | None]:
    """El punto en la versión nueva y su suceso ("corrige", "no" o None). Quita de `nuevos` lo que ya es este punto.
    `visto`: lo que hay escrito en su lugar (lugares.leer), que manda sobre lo que vio o dudó la revisión."""
    if donde and donde[0] == "igual":
        nuevos[:] = [x for x in nuevos if not _pisa((x["inicio"], x["fin"]), donde[1:])]   # lo vio otra vez
        return {**p, "inicio": donde[1], "fin": donde[2]}, None
    if visto and visto[0] == "c":   # su corrección está en su lugar
        return {**p, "inicio": visto[1], "fin": visto[2], "correccion": completo[visto[1]:visto[2]]}, "corrige"
    if visto and visto[0] == "f":   # su lugar sigue con el error, aunque la revisión no lo viera: sigue abierto
        nuevos[:] = [x for x in nuevos if not (x["tipo"] == p["tipo"] and _pisa((x["inicio"], x["fin"]), visto[1:]))]
        return {**p, "inicio": visto[1], "fin": visto[2], "fragmento": completo[visto[1]:visto[2]]}, None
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
    if lugar is None:   # su oración ya no está: queda resuelto en silencio (no se corrigió en su lugar)
        return {**p, "inicio": 0, "fin": 0, "correccion": "",
                "estado": "resuelto" if p["estado"] in ABIERTOS else p["estado"]}, None
    inicio, fin = lugar
    # Ahí ya no hay nada que corregir. Un punto cerrado que se escribió mal otra vez queda cerrado: el nuevo se agrega.
    cerrado = {**p, "inicio": inicio, "fin": fin, "correccion": ahora}
    return cerrado, "corrige" if igual is None and p["estado"] != "resuelto" else None


def rehacer(trabajo: dict, version: dict, nuevos: list[dict], segura: bool) -> dict:
    """{"trabajo": con el texto y los puntos de la versión, "sucesos": [(n, "corrige" o "no")], "corrigio": [...]}.

    `nuevos`: lo que vio la revisión de las oraciones que cambiaron, ya en la versión. `segura`: esa revisión respondió
    sin dudas (si dudó, un punto tocado que no tiene su corrección queda como estaba). Los sucesos los cuenta
    metodo.py; `corrigio` dice, de cada punto corregido, su tipo, lo que estaba, lo que escribió ahora y su cita."""
    from tutor import lugares
    from tutor.revisar import oraciones
    completo, viejas, nuevos = version["texto"], oraciones(trabajo["texto"]), list(nuevos)
    quedan, sucesos, corrigio, vistos = [], [], [], lugares.leer(trabajo, completo)
    for p in trabajo["puntos"]:
        visto = vistos.get(p["n"]) if p["estado"] in ABIERTOS else None
        punto, suceso = _seguir(p, _donde(p, viejas, version, completo), nuevos, completo, segura, visto)
        quedan.append(punto)
        if suceso:
            sucesos.append((p["n"], suceso))
        if suceso == "corrige":
            corrigio.append({"inicio": punto["inicio"], "fin": punto["fin"], "tipo": p["tipo"], "antes": p["fragmento"],
                             "ahora": punto["correccion"], "cita": p["cita"]})
    siguiente = max([p["n"] for p in quedan] + [0]) + 1
    for k, x in enumerate(nuevos):
        quedan.append({**x, "n": siguiente + k, "estado": "pendiente", "ayudas": 0, "fallos": 0})
    quedan.sort(key=lambda p: (p["inicio"], p["fin"], p["n"]))
    corrigio.sort(key=lambda c: (c["inicio"], c["fin"]))
    return {"trabajo": {**trabajo, "texto": completo, "puntos": quedan}, "sucesos": sucesos, "corrigio": corrigio}
