"""Comprobar lo que leyó la IA: de los errores propuestos quedan solo los seguros (PLAN, tarea 09).

Va aparte de revisar.py para que ningún archivo pase de 300 líneas; revisar.py expone `comprobar` y `revisar`.

Cada error propuesto se parte en sus cambios mínimos, pieza a pieza (palabras y signos): un cambio, un punto. Una
enumeración sin dos comas son dos puntos, y dos lecturas que copiaron más o menos contexto dan el mismo cambio.

- Lo que no está tal cual en su oración no se puede comprobar: cuenta como dudoso. Lo que no cambia nada se descarta.
- Una tilde de una palabra que no es diacrítica la decide el código (`acentuacion.verificar_palabra` con el léxico del
  manual): si cumple la regla es segura, aunque la vea una sola lectura; si no, se descarta.
- Lo demás (diacríticas, signos, concordancia, otros) es seguro solo si las dos lecturas lo ven en el mismo lugar y con
  el mismo cambio. Si no, es dudoso y no se muestra. No hay una tercera IA que decida.
- La cita debe estar en su página; si no, se busca en las páginas de su tema; si tampoco, queda sin cita ni página.
"""
from __future__ import annotations

import difflib
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor

import acentuacion
import citas
import temas_manual
from tutor import manual

LECTURAS = 2
FALLOS_MANUAL = (manual.IndiceCaido, manual.TemaDesconocido)
_PIEZA = re.compile(r"[\w\u0300-\u036f]+|[^\w\s]")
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


# --- Un error, en sus cambios mínimos ---

def _piezas(texto: str) -> list[tuple[str, int, int]]:
    return [(unicodedata.normalize("NFKC", m.group()), m.start(), m.end()) for m in _PIEZA.finditer(texto)]


def _cambios(texto: str, error: dict) -> list[dict] | None:
    """[{inicio, fin, fragmento, correccion}] en el texto del alumno, o None si el error no está tal cual.

    Poner o quitar un signo se ancla en la pieza de al lado («peras» → «peras,»), para que se vea dónde va."""
    inicio, fin = error.get("inicio"), error.get("fin")
    if type(inicio) is not int or type(fin) is not int or not 0 <= inicio < fin <= len(texto):
        return None
    original = [(t, a + inicio, b + inicio) for t, a, b in _piezas(texto[inicio:fin])]
    escrito, nuevo = _piezas(error.get("fragmento") or ""), _piezas(error.get("correccion") or "")
    if [t for t, _, _ in original] != [t for t, _, _ in escrito]:
        return None
    pares = difflib.SequenceMatcher(None, [t for t, _, _ in escrito], [t for t, _, _ in nuevo], autojunk=False)
    cambios = []
    for tipo, i1, i2, j1, j2 in pares.get_opcodes():
        if tipo == "equal":
            continue
        if i1 == i2 or j1 == j2:
            if i1 > 0:
                i1, j1 = i1 - 1, j1 - 1
            elif i2 < len(original):
                i2, j2 = i2 + 1, j2 + 1
            else:
                return None
        de, hasta = original[i1][1], original[i2 - 1][2]
        correccion = error["correccion"][nuevo[j1][1]:nuevo[j2 - 1][2]] if j2 > j1 else ""
        cambios.append({"inicio": de, "fin": hasta, "fragmento": texto[de:hasta], "correccion": correccion})
    return cambios


def _clave(cambio: dict) -> tuple:
    return cambio["inicio"], cambio["fin"], " ".join(unicodedata.normalize("NFC", cambio["correccion"]).split())


def _de_tilde(cambio: dict) -> tuple[str, str] | None:
    """(escrita, corregida) si el cambio es la tilde de una palabra que no es diacrítica: la comprueba el código."""
    escrita, corregida = (unicodedata.normalize("NFC", cambio[c]) for c in ("fragmento", "correccion"))
    if not (acentuacion.PALABRA.fullmatch(escrita) and acentuacion.PALABRA.fullmatch(corregida)):
        return None
    if not acentuacion.solo_difiere_en_tildes(escrita, corregida) or acentuacion.es_diacritica(escrita):
        return None
    return escrita, corregida


# --- La cita en su página ---

def _cita(crudo: dict, teoria: dict) -> tuple[str, int | None]:
    """(cita, página) si la cita está en esa página o en otra de su tema; si no, ("", None)."""
    tema, plana = crudo.get("tema"), citas.plano(crudo.get("cita"))
    if not plana or not isinstance(tema, str):
        return "", None
    if tema not in teoria:
        try:
            teoria[tema] = manual.teoria_de([tema])
        except FALLOS_MANUAL:
            teoria[tema] = []
    dentro = [p for p in teoria[tema] if f" {plana} " in f" {citas.plano(p['texto'])} "]
    propia = [p for p in dentro if p["pagina"] == crudo.get("pagina")]
    elegida = (propia or dentro or [None])[0]
    return (crudo["cita"], elegida["pagina"]) if elegida else ("", None)


def _punto(n: int, crudo: dict, teoria: dict) -> dict:
    cita, pagina = _cita(crudo, teoria)
    return {"n": n, "tipo": crudo["tipo"], "tema": crudo.get("tema") or "", "inicio": crudo["inicio"],
            "fin": crudo["fin"], "fragmento": crudo["fragmento"], "correccion": crudo["correccion"], "cita": cita,
            "pagina": pagina, "por_que": crudo.get("por_que") or "", "estado": "pendiente", "ayudas": 0, "fallos": 0}


# --- Comprobar y revisar ---

def comprobar(texto: str, lecturas: list[dict]) -> dict:
    """{"puntos": [Punto] seguros, en el orden del texto y sin repetir, "dudosos": cuántos no se muestran}.

    `lecturas` son salidas de leer.leer sobre `texto`; una que falló no aporta nada."""
    seguros, vistos, sin_lugar, dudosos_leer = {}, [], set(), 0
    for lectura in lecturas:
        if not isinstance(lectura, dict) or not isinstance(lectura.get("errores"), list):
            continue
        dudosos_leer = max(dudosos_leer, int(lectura.get("dudosos") or 0))
        propios = {}
        for error in lectura["errores"]:
            cambios = _cambios(texto, error)
            if cambios is None:
                sin_lugar.add((error.get("oracion"), error.get("fragmento"), error.get("correccion")))
            for cambio in cambios or []:
                crudo, tilde = {**error, **cambio}, _de_tilde(cambio)
                if tilde is None:
                    propios.setdefault(_clave(cambio), crudo)
                elif acentuacion.verificar_palabra(*tilde, lexico_del_manual())[0]:
                    seguros.setdefault(_clave(cambio), {**crudo, "tipo": "tilde"})
        vistos.append(propios)
    comunes = set.intersection(*map(set, vistos)) if len(vistos) >= LECTURAS else set()
    for clave in comunes:
        seguros.setdefault(clave, vistos[0][clave])
    dudosos = {clave for propios in vistos for clave in propios} - set(seguros)
    teoria: dict = {}
    puntos = [_punto(n, seguros[clave], teoria) for n, clave in enumerate(sorted(seguros), 1)]
    return {"puntos": puntos, "dudosos": len(dudosos) + len(sin_lugar) + dudosos_leer}


def revisar(texto: str, fecha) -> dict:
    """Las dos lecturas a la vez (tarea 08) y lo que queda seguro, en las formas de `revisar_texto`:

    {"hay_que_trabajar": True, "puntos", "dudosos"}; {"bien_escrito": True, "temas"} solo si las dos lecturas
    respondieron sin errores ni dudosos; {"sin_errores_seguros": True, "motivo": "duda", "dudosos"} o
    {"sin_errores_seguros": True, "motivo": "tema_no_visto"}; {"no_se_pudo": True, "motivo"} si fallaron las dos."""
    from tutor import leer   # leer usa revisar.oraciones: se importa aquí para no hacer un ciclo
    with ThreadPoolExecutor(max_workers=LECTURAS) as hilos:
        lecturas = list(hilos.map(lambda _: leer.leer(texto, fecha), range(LECTURAS)))
    if any(lectura.get("sin_temas_vistos") for lectura in lecturas):
        return {"sin_errores_seguros": True, "motivo": "tema_no_visto"}
    buenas = [lectura for lectura in lecturas if isinstance(lectura.get("errores"), list)]
    if not buenas:
        return {"no_se_pudo": True, "motivo": "; ".join(str(x.get("motivo", "")) for x in lecturas)[:300]}
    hallado = comprobar(texto, lecturas)
    if hallado["puntos"]:
        return {"hay_que_trabajar": True, **hallado}
    if hallado["dudosos"] or len(buenas) < LECTURAS:
        return {"sin_errores_seguros": True, "motivo": "duda", "dudosos": hallado["dudosos"]}
    return {"bien_escrito": True, "temas": buenas[0].get("temas", [])}
