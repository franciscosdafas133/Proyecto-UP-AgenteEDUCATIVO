"""Comprobar lo que leyó la IA: de los errores propuestos quedan solo los seguros (PLAN, tarea 09).

Va aparte de revisar.py para que ningún archivo pase de 300 líneas; revisar.py expone `comprobar` y `revisar`.

Cada propuesta se aplica a su oración entera y el resultado se alinea con el original pieza por pieza (palabras y
signos, sin espacios). Cada cambio mínimo se nombra por su lugar en la oración (un hueco o un tramo de piezas) y las
piezas nuevas: dos lecturas coinciden si nombran igual el cambio, aunque copien más o menos contexto o peguen la coma a
otra palabra. A qué palabra se pega lo que se muestra se elige después de comparar.

- Lo que no está tal cual en su oración, o está más de una vez en ella, no se puede ubicar: es dudoso. Lo que no cambia
  nada se descarta.
- Tildes. `acentuacion.verificar_palabra` sabe si una forma es válida, no si va en ese contexto («compro» y «compró»
  existen las dos). Por el principio 5 (precisión primero), que manda sobre el paso 2 de la tarea (decisión del
  orquestador, 29/12): quitar una tilde sin mover la sílaba fuerte (exámen → examen) lo decide el código con una sola
  lectura; poner o mover una tilde pide que las dos lecturas coincidan y que pase la regla. Una tilde que no cumple la
  regla se descarta; la que descarta el léxico del manual es dudosa. Solo cuenta como tilde la propuesta de tipo tilde
  que cambia una sola palabra: la tilde de una reescritura más grande no se separa.
- Lo demás (diacríticas, signos, concordancia, otros) es seguro solo si lo ven las dos lecturas. No hay una tercera IA.
- Dos cambios distintos en el mismo lugar se contradicen: los dos son dudosos. Salvo signos distintos en el mismo lugar
  o concordancias (signos.py): las dos lecturas coinciden en dónde está el error; queda una corrección y la otra es
  alternativa.
- Cada signo es un punto; los cambios de una misma propuesta de otro tipo forman uno solo, con su tramo.
- La cita debe estar en una página enviada a la lectura de su tema (nunca de un subtema aún no visto); si no está en la
  suya, se busca en las otras; si tampoco, el punto queda sin cita ni página.
- Si una de las dos lecturas se cortó por el plazo, la otra respondió y queda tiempo en el turno, se relee una sola
  vez (tarea 21): una lectura lenta no vuelve dudoso un error que las dos verían.
"""
from __future__ import annotations

import contextvars
import difflib
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor

import acentuacion
import citas
import temas_manual
from tutor import manual, modelo, signos

LECTURAS = 2
MIN_RELECTURA_S = 6.0   # tiempo del turno que hace falta para releer (una lectura suele tardar de 1 a 4 s)
FALLOS_MANUAL = (manual.IndiceCaido, manual.TemaDesconocido)
_PIEZA = re.compile(r"[\w\u0300-\u036f]+|[^\w\s]")
_ANTES_DE_CIERRE = re.compile(r"\s+(?=[,.;:!?)\]»”…])")   # en español no va espacio antes de estos signos
_LEXICO: list = []   # el léxico del manual, calculado una sola vez


def lexico_del_manual():
    """Frecuencia de cada palabra en la teoría del manual, o None si el manual no está disponible."""
    if not _LEXICO:
        try:
            temas = sorted({d["tema"] for d in temas_manual.paginas().values()})
            _LEXICO.append(acentuacion.lexico_de(p["texto"] for p in manual.teoria_de(temas)))
        except FALLOS_MANUAL:
            return None
    return _LEXICO[0]


# --- Una propuesta, en sus cambios mínimos ---

def _clave_pieza(pieza: str) -> str:
    """Como la vio la lectura (NFKC, «‹» por «<»), para comparar el original con lo que propone."""
    return unicodedata.normalize("NFKC", pieza).replace("‹", "<").replace("›", ">")


def _piezas(texto: str) -> list[tuple[str, int, int]]:
    """(clave, inicio, fin) de cada palabra o signo; los caracteres invisibles no son piezas."""
    return [(_clave_pieza(m.group()), m.start(), m.end()) for m in _PIEZA.finditer(texto)
            if not all(unicodedata.category(c) in ("Cf", "Cc") for c in m.group())]


def _alinear(viejas: list, nuevas: list) -> list[tuple[int, int, int, int]]:
    """Cambios (i1, i2, j1, j2) de las piezas viejas a las nuevas; un reemplazo de igual largo, pieza por pieza."""
    a, b = [p[0] for p in viejas], [p[0] for p in nuevas]
    cambios = []
    for tipo, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tipo == "replace" and i2 - i1 == j2 - j1:
            cambios += [(i1 + k, i1 + k + 1, j1 + k, j1 + k + 1) for k in range(i2 - i1) if a[i1 + k] != b[j1 + k]]
        elif tipo != "equal":
            cambios.append((i1, i2, j1, j2))
    return cambios


def _edicion(frase: str, nueva: str, viejas: list, nuevas: list, i1: int, i2: int, j1: int, j2: int):
    """(desde, hasta, texto nuevo) en la oración, y las piezas (primera, última) que se muestran, o None."""
    if i2 > i1 and j2 > j1:
        return (viejas[i1][1], viejas[i2 - 1][2], nueva[nuevas[j1][1]:nuevas[j2 - 1][2]]), (i1, i2 - 1)
    desde = viejas[i1 - 1][2] if i1 else 0
    hasta = viejas[i2][1] if i2 < len(viejas) else len(frase)
    texto = nueva[nuevas[j1 - 1][2] if j1 else 0:nuevas[j2][1] if j2 < len(nuevas) else len(nueva)]
    if i1:                           # poner o quitar: se pega a la pieza de antes, o a la de después si no hay
        return (desde, hasta, texto), (i1 - 1, max(i1 - 1, i2 - 1))
    if i2 < len(viejas):
        return (desde, hasta, texto), (i1, i2)
    return None


def _cambios(texto: str, error: dict, partes: dict) -> list[dict] | None:
    """Los cambios mínimos de una propuesta, o None si no se puede ubicar tal cual y una sola vez en su oración."""
    oracion, inicio, fin = partes.get(error.get("oracion")), error.get("inicio"), error.get("fin")
    if oracion is None or type(inicio) is not int or type(fin) is not int or error.get("veces") != 1:
        return None
    base, frase = oracion["inicio"], oracion["texto"]
    if not base <= inicio < fin <= oracion["fin"]:
        return None
    if [p[0] for p in _piezas(texto[inicio:fin])] != [p[0] for p in _piezas(error.get("fragmento") or "")]:
        return None
    nueva = frase[:inicio - base] + (error.get("correccion") or "") + frase[fin - base:]
    viejas, nuevas = _piezas(frase), _piezas(nueva)
    cambios = []
    for i1, i2, j1, j2 in _alinear(viejas, nuevas):
        hecho = _edicion(frase, nueva, viejas, nuevas, i1, i2, j1, j2)
        if hecho is None:
            return None
        (desde, hasta, nuevo), (a, b) = hecho
        palabras = (frase[viejas[i1][1]:viejas[i1][2]], nueva[nuevas[j1][1]:nuevas[j1][2]]) \
            if i2 - i1 == 1 and j2 - j1 == 1 else None
        cambios.append({"clave": (oracion["n"], i1, i2, tuple(p[0] for p in nuevas[j1:j2])), "error": error,
                        "edicion": (base + desde, base + hasta, nuevo), "palabras": palabras,
                        "muestra": (base + viejas[a][1], base + viejas[b][2])})
    return cambios


def _tilde(error: dict, cambios: list[dict]) -> str | None:
    """Qué dice el código de una tilde: "segura", "dudosa", "descartada", "dos" (pide las dos lecturas) o None."""
    if error.get("tipo") != "tilde" or len(cambios) != 1 or cambios[0]["palabras"] is None:
        return None
    escrita, corregida = (unicodedata.normalize("NFC", p) for p in cambios[0]["palabras"])
    if not (acentuacion.PALABRA.fullmatch(escrita) and acentuacion.PALABRA.fullmatch(corregida)):
        return None
    if not acentuacion.solo_difiere_en_tildes(escrita, corregida) or acentuacion.es_diacritica(escrita):
        return None
    if not acentuacion.verificar_palabra(escrita, corregida)[0]:
        return "descartada"
    if not acentuacion.verificar_palabra(escrita, corregida, lexico_del_manual())[0]:
        return "dudosa"
    quita = any(c in acentuacion.CON_TILDE for c in escrita.casefold()) \
        and not any(c in acentuacion.CON_TILDE for c in corregida.casefold())
    return "segura" if quita else "dos"


# --- Juntar, agrupar y mostrar ---

def _chocan(una: tuple, otra: tuple) -> bool:
    """¿Dos cambios distintos tocan el mismo lugar de la misma oración?"""
    return una != otra and una[0] == otra[0] and (una[1:3] == otra[1:3] or (una[1] < otra[2] and otra[1] < una[2]))


def _cita(error: dict, paginas: dict) -> tuple[str, int | None]:
    """(cita, página) si la cita está en su página o en otra enviada de su tema; si no, ("", None)."""
    plana = citas.plano(error.get("cita"))
    if not plana:
        return "", None
    dentro = [n for n, p in sorted(paginas.items())
              if p.get("tema") == error.get("tema") and f" {plana} " in f" {citas.plano(p.get('texto'))} "]
    if not dentro:
        return "", None
    return error["cita"], error["pagina"] if error.get("pagina") in dentro else dentro[0]


def _aplicar(texto: str, cambios: list[dict], desde: int, hasta: int) -> str:
    """El tramo desde..hasta del texto con las ediciones de `cambios`."""
    corregido, cursor = [], desde
    for de, a, nuevo in sorted(c["edicion"] for c in cambios):
        corregido += [texto[cursor:de], nuevo]
        cursor = a
    corregido.append(texto[cursor:hasta])
    return _ANTES_DE_CIERRE.sub("", "".join(corregido).strip())


def _punto(texto: str, cambios: list[dict], paginas: dict, alternos: list = ()) -> dict:
    """Un punto con su tramo en el texto del alumno y la corrección aplicada en él. `alternos`: otras correcciones
    válidas del mismo lugar (signos.py); el tramo las abarca y van en `alternativas`."""
    todos = cambios + [c for otro in alternos for c in otro]
    desde = min([c["muestra"][0] for c in todos] + [c["edicion"][0] for c in todos])
    hasta = max([c["muestra"][1] for c in todos] + [c["edicion"][1] for c in todos])
    tramo = texto[desde:hasta]
    inicio, fin = desde + len(tramo) - len(tramo.lstrip()), hasta - (len(tramo) - len(tramo.rstrip()))
    error = cambios[0]["error"]
    cita, pagina = _cita(error, paginas)
    punto = {"n": 0, "tipo": error["tipo"], "tema": error.get("tema") or "", "inicio": inicio, "fin": fin,
             "fragmento": texto[inicio:fin], "correccion": _aplicar(texto, cambios, desde, hasta),
             "cita": cita, "pagina": pagina, "por_que": error.get("por_que") or "", "estado": "pendiente",
             "ayudas": 0, "fallos": 0}
    return {**punto, "alternativas": [_aplicar(texto, otro, desde, hasta) for otro in alternos]} if alternos else punto


# --- Comprobar y revisar ---

def comprobar(texto: str, lecturas: list[dict], paginas: dict | None = None) -> dict:
    """{"puntos": [Punto] seguros, en el orden del texto y sin repetir, "dudosos": cuántos no se muestran}.

    `lecturas` son salidas de leer.leer sobre `texto` (una que falló no aporta nada); `paginas`, las que se enviaron a
    la lectura: {página: {tema, texto}}."""
    from tutor.revisar import oraciones   # revisar.py importa este módulo al final
    partes = {o["n"]: o for o in oraciones(texto)}
    seguros, vistos, dudosas, sin_lugar, propuestas, de_leer = _leidas(texto, lecturas, partes)
    for clave in set.intersection(*map(set, vistos)) if len(vistos) >= LECTURAS else ():
        seguros.setdefault(clave, vistos[0][clave])
    pares = signos.mismo_lugar(vistos, paginas or {}, _cita)   # signos o concordancias en el mismo lugar: seguro
    for cambio in (c for par in pares for c in par["elegidos"]):
        seguros.setdefault(cambio["clave"], cambio)
    todas = dudosas | {k for propios in vistos for k in propios}
    todas -= {k for par in pares for k in par["claves"]} - set(seguros)   # la otra forma no es una duda
    for clave in [k for k in seguros if any(_chocan(k, otra) for otra in todas)]:
        del seguros[clave]
    alternos = {par["elegidos"][0]["clave"]: par["alternos"] for par in pares}
    grupos = signos.grupos(set(seguros), propuestas, [[c["clave"] for c in par["elegidos"]] for par in pares])
    puntos = [_punto(texto, [seguros[k] for k in grupo], paginas or {}, next((alternos[k] for k in grupo
                                                                              if k in alternos), ()))
              for grupo in grupos]
    puntos.sort(key=lambda p: (p["inicio"], p["fin"]))
    for n, punto in enumerate(puntos, 1):
        punto["n"] = n
    dudosos = len(signos.grupos(todas - set(seguros), propuestas)) + len(sin_lugar) + de_leer
    return {"puntos": puntos, "dudosos": dudosos}


def _leidas(texto: str, lecturas: list[dict], partes: dict) -> tuple:
    """(seguros por el código, lo que vio cada lectura, dudosas, sin lugar, propuestas, dudosos de leer)."""
    seguros, vistos, dudosas, sin_lugar, propuestas, de_leer = {}, [], set(), set(), [], 0
    for lectura in lecturas:
        if not isinstance(lectura, dict) or not isinstance(lectura.get("errores"), list):
            continue
        de_leer, propios = max(de_leer, int(lectura.get("dudosos") or 0)), {}
        for error in lectura["errores"]:
            cambios = _cambios(texto, error, partes)
            if cambios is None:
                sin_lugar.add((error.get("oracion"), error.get("fragmento"), error.get("correccion")))
                continue
            propuestas.append((error, [c["clave"] for c in cambios]))
            veredicto = _tilde(error, cambios)
            for cambio in cambios if veredicto != "descartada" else []:
                if veredicto == "dudosa":
                    dudosas.add(cambio["clave"])
                    continue
                propios.setdefault(cambio["clave"], cambio)
                if veredicto == "segura":
                    seguros.setdefault(cambio["clave"], cambio)
        vistos.append(propios)
    return seguros, vistos, dudosas, sin_lugar, propuestas, de_leer


def _leer(texto: str, fecha) -> dict:
    """Una lectura; si se cae por lo que sea, cuenta como fallida y la otra sigue valiendo."""
    from tutor import leer, por_partes   # leer usa revisar.oraciones: se importa aquí para no hacer un ciclo
    try:
        return por_partes.leer(texto, fecha, leer.leer)
    except Exception as exc:   # noqa: BLE001 - una lectura rota no tumba la revisión
        return {"no_se_pudo": True, "motivo": f"{type(exc).__name__}: {exc}"[:300],
                "por_tiempo": isinstance(exc, modelo.SinTiempo)}


def _lecturas(texto: str, fecha) -> list[dict]:
    """Las dos lecturas a la vez, cada una con el tiempo del turno; la que se cortó por el plazo se relee una vez si
    la otra respondió y queda tiempo."""
    with ThreadPoolExecutor(max_workers=LECTURAS) as hilos:
        lecturas = list(hilos.map(lambda ctx: ctx.run(_leer, texto, fecha),
                                  [contextvars.copy_context() for _ in range(LECTURAS)]))
    cortadas = [i for i, lectura in enumerate(lecturas) if lectura.get("por_tiempo")]
    otras_bien = all(isinstance(x.get("errores"), list) for i, x in enumerate(lecturas) if i not in cortadas)
    if len(cortadas) == 1 and otras_bien and modelo.restante() >= MIN_RELECTURA_S:
        lecturas[cortadas[0]] = _leer(texto, fecha)
    return lecturas


def _paginas(fecha) -> dict:
    from tutor import leer
    try:
        return leer.paginas(fecha)
    except FALLOS_MANUAL:
        return {}


def _con_una_lectura(texto: str, lecturas: list[dict], buenas: list[dict], paginas: dict) -> dict:
    """Lo que ven las dos lecturas, más lo que ve UNA si pasa todos los controles del código (cita, fragmento, regla de
    la tilde). 29/12, 8 textos × 3 vueltas: exigir las dos encontraba el 93 %; así, el 100 %, sin inventar."""
    juntas = comprobar(texto, lecturas, paginas)
    lugares = {(p["inicio"], p["fin"]) for p in juntas["puntos"]}
    extra = []
    for una in buenas:
        for p in comprobar(texto, [una, una], paginas)["puntos"]:
            if not any(p["inicio"] < b and a < p["fin"] for a, b in lugares):
                lugares.add((p["inicio"], p["fin"]))
                extra.append(p)
    puntos = sorted(juntas["puntos"] + extra, key=lambda p: p["inicio"])
    for i, p in enumerate(puntos, start=1):
        p["n"] = i
    return {"puntos": puntos, "dudosos": max(0, juntas["dudosos"] - len(extra))}


def revisar(texto: str, fecha) -> dict:
    """Las dos lecturas a la vez (tarea 08) y lo que queda seguro, en las formas de `revisar_texto`:

    {"hay_que_trabajar": True, "puntos", "dudosos"}; {"bien_escrito": True, "temas"} solo si las dos lecturas
    respondieron sin errores ni dudosos; {"sin_errores_seguros": True, "motivo": "duda", "dudosos"} o
    {"sin_errores_seguros": True, "motivo": "tema_no_visto"}; {"no_se_pudo": True, "motivo"} si fallaron las dos."""
    lecturas = _lecturas(texto, fecha)
    if any(lectura.get("sin_temas_vistos") for lectura in lecturas):
        return {"sin_errores_seguros": True, "motivo": "tema_no_visto"}
    buenas = [lectura for lectura in lecturas if isinstance(lectura.get("errores"), list)]
    if not buenas:
        return {"no_se_pudo": True, "motivo": "; ".join(str(x.get("motivo", "")) for x in lecturas)[:300]}
    hallado = _con_una_lectura(texto, lecturas, buenas, _paginas(fecha))
    if hallado["puntos"]:
        return {"hay_que_trabajar": True, **hallado}
    if hallado["dudosos"] or len(buenas) < LECTURAS:
        return {"sin_errores_seguros": True, "motivo": "duda", "dudosos": hallado["dudosos"]}
    return {"bien_escrito": True, "temas": buenas[0].get("temas", [])}
