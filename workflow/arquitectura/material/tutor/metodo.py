"""La escalera de ayudas: el método de PLAN/1-PROCESO.md («El método»), en un solo lugar.

Dado un trabajo y lo que pasó con su punto, dice cómo queda el punto y qué ayuda toca. Funciones puras: sin IA, sin
frases para el alumno y sin llamar a nadie. No cambia lo que recibe. La oración del punto la arma quien llama.

| Ayuda    | Lleva                                    | Nunca lleva                          |
| 1        | tipo general y oración                   | subtipo, palabra, regla, corrección  |
| 2        | + la regla del manual, con su palabra    | la corrección                        |
|          |   corregida tapada                       |                                      |
| 3        | + dónde está                             | la corrección                        |
| solución | corrección, regla, página y por qué      | —                                    |
"""
from __future__ import annotations

import copy
import re
import unicodedata
from typing import Callable

PEDIR_RESPUESTA_AVANZA = True  # Por confirmar con la docente: pedir la respuesta da la ayuda siguiente.

SUCESOS = ("abre", "se_trabo", "pide_respuesta", "fallo", "encuentra", "parcial", "corrige")
ABIERTOS = ("pendiente", "encontrado")
MAX_AYUDAS, MAX_FALLOS = 3, 2
TAPA = "___"
FORMAS_DESDE = 3  # una corrección de 3 letras o más tapa también las palabras que empiezan por ella («países»)


class SucesoDesconocido(ValueError):
    pass


class PuntoInvalido(ValueError):
    """El `n` pedido no existe o el punto ya está cerrado para ese suceso."""


class SinOracion(ValueError):
    """Quien llama no dio la oración del punto: aquí no se cortan oraciones."""


# --- La ayuda de cada nivel -------------------------------------------------------------------------------------

def _nfc(texto) -> str:
    return unicodedata.normalize("NFC", texto) if isinstance(texto, str) else ""


def _palabras(texto: str) -> list[str]:
    return re.findall(r"\w+", _nfc(texto).lower())


def _tapar(cita: str, punto: dict) -> str:
    """La cita con la corrección y cada palabra que cambió respecto de lo que escribió, y sus formas, tapadas."""
    escrito = set(_palabras(punto["fragmento"]))
    tapar = [_nfc(punto["correccion"]).strip()] + [p for p in _palabras(punto["correccion"]) if p not in escrito]
    cita = _nfc(cita)
    for palabra in sorted({p for p in tapar if p}, key=len, reverse=True):
        resto = r"\w*" if len(palabra) >= FORMAS_DESDE else r"(?!\w)"
        cita = re.sub(rf"(?<!\w){re.escape(palabra)}{resto}", TAPA, cita, flags=re.IGNORECASE)
    return cita


def ayuda_para(punto: dict, nivel, oracion: str) -> dict:
    """La Ayuda del nivel 1, 2, 3 o "solucion", solo con lo que ese nivel permite.

    La oración la arma quien llama (`revisar.oraciones`): aquí no se cortan oraciones.
    """
    if not isinstance(oracion, str):
        raise SinOracion("ayuda_para necesita la oración del punto")
    punto = _limpio(punto)
    ayuda = {"nivel": nivel, "tipo": punto["tipo"], "oracion": oracion}
    if nivel == "solucion" and not punto["correccion"].strip():   # análisis sin respuesta segura (tarea 18)
        return {**ayuda, "regla": punto["cita"], "pagina": punto["pagina"], "sin_respuesta_segura": True}
    if nivel == "solucion":
        return {**ayuda, "regla": punto["cita"], "lugar": punto["fragmento"], "correccion": punto["correccion"],
                "por_que": punto["por_que"], "pagina": punto["pagina"]}
    if nivel not in (1, 2, 3):
        raise ValueError(f"nivel de ayuda desconocido: {nivel!r}")
    if nivel >= 2:
        ayuda["regla"] = _tapar(punto["cita"], punto)
    if nivel == 3:
        ayuda["lugar"] = punto["fragmento"]
    return ayuda


def regla_corregida(punto: dict, pendientes: list[dict]) -> str:
    """La regla (cita) de un punto que acaba de corregir, para decirle por qué está bien sin inventar: tapa lo que
    adelantaría un punto pendiente (su corrección y lo que cambia)."""
    cita = _nfc(punto.get("cita") if isinstance(punto, dict) else "")
    for pendiente in pendientes:
        cita = _tapar(cita, _limpio(pendiente))
    return cita.strip()


# --- Lo que pasa con un punto -----------------------------------------------------------------------------------

def _entero(valor, tope: int) -> int:
    return min(tope, max(0, valor)) if isinstance(valor, int) and not isinstance(valor, bool) else 0


def _limpio(punto: dict) -> dict:
    """Una copia con todos los campos: lo que falta o no se entiende queda vacío o en cero."""
    limpio = copy.deepcopy(punto) if isinstance(punto, dict) else {}
    for clave in ("tipo", "tema", "fragmento", "correccion", "cita", "por_que"):
        limpio[clave] = _nfc(limpio.get(clave))
    pagina = limpio.get("pagina")
    limpio["pagina"] = pagina if isinstance(pagina, int) and not isinstance(pagina, bool) else None
    limpio["estado"] = limpio.get("estado") if limpio.get("estado") in (*ABIERTOS, "resuelto", "explicado") \
        else "pendiente"
    limpio["ayudas"], limpio["fallos"] = _entero(limpio.get("ayudas"), MAX_AYUDAS), _entero(limpio.get("fallos"),
                                                                                             MAX_FALLOS)
    return limpio


def _subir(punto: dict) -> object:
    """La ayuda siguiente; después de la 3, la solución."""
    if punto["ayudas"] >= MAX_AYUDAS:
        punto["estado"] = "explicado"
        return "solucion"
    punto["ayudas"] += 1
    return punto["ayudas"]


def paso(punto: dict, suceso: str) -> tuple[dict, object]:
    """El punto actualizado y el nivel que toca (1-3, "solucion" o None si el punto quedó cerrado).

    Un punto sin abrir se abre primero (ayuda 1, cuentas en cero) y recién ahí cuenta el suceso. Un fallo en un punto
    que nunca se mostró suma el fallo y lo deja en la ayuda 1: no salta a la 2 sin haber visto la 1 (revisión R1).
    """
    if suceso not in SUCESOS:
        raise SucesoDesconocido(f"suceso desconocido: {suceso!r}")
    punto = _limpio(punto)
    if punto["estado"] not in ABIERTOS:
        return punto, None  # cerrado: `corrige` sobre un punto explicado lo deja explicado
    if suceso == "corrige":
        punto["estado"] = "resuelto"
        return punto, None
    if punto["ayudas"] == 0:
        punto["ayudas"], punto["fallos"] = 1, 0
        if suceso == "fallo":
            punto["fallos"] = 1
            return punto, 1
    if suceso == "se_trabo" or (suceso == "pide_respuesta" and PEDIR_RESPUESTA_AVANZA):
        return punto, _subir(punto)
    if suceso == "fallo":
        punto["fallos"] = min(MAX_FALLOS, punto["fallos"] + 1)
        if punto["fallos"] >= MAX_FALLOS:
            punto["estado"] = "explicado"
            return punto, "solucion"
        return punto, _subir(punto)
    if suceso == "encuentra":
        punto["estado"] = "encontrado"
    return punto, punto["ayudas"]  # abre, encuentra, parcial y pedir sin avanzar: no cuentan nada


# --- Lo que pasa con el trabajo ---------------------------------------------------------------------------------

def _abierto(trabajo: dict) -> int | None:
    return next((i for i, p in enumerate(trabajo["puntos"]) if _limpio(p)["estado"] in ABIERTOS), None)


def _elegir(trabajo: dict, suceso: str, n: int | None) -> int | None:
    """El lugar del punto al que le pasó el suceso: el de `n` o el actual."""
    if n is None:
        return _abierto(trabajo)
    lugar = next((i for i, p in enumerate(trabajo["puntos"]) if isinstance(p, dict) and p.get("n") == n), None)
    if lugar is None:
        raise PuntoInvalido(f"no hay punto {n}")
    if _limpio(trabajo["puntos"][lugar])["estado"] not in ABIERTOS and suceso != "corrige":
        raise PuntoInvalido(f"el punto {n} ya está cerrado")
    return lugar


def avanzar(trabajo: dict, suceso: str, n: int | None = None,
            oracion_de: Callable[[dict], str] | None = None) -> tuple[dict, dict | str]:
    """El trabajo con el punto actualizado y la Ayuda que toca, o "terminado" si no queda ningún punto abierto.

    `n` elige el punto cuando lo que pasó no es con el actual (corrige, falla o encuentra otro). Si el punto quedó
    cerrado, se da la ayuda del punto abierto, abriéndolo si hace falta. `oracion_de(punto)` da su oración.
    """
    if suceso not in SUCESOS:
        raise SucesoDesconocido(f"suceso desconocido: {suceso!r}")
    if oracion_de is None:
        raise SinOracion("avanzar necesita oracion_de(punto)")
    trabajo = copy.deepcopy(trabajo)
    trabajo["puntos"] = [_limpio(p) for p in trabajo.get("puntos") or []]
    lugar = _elegir(trabajo, suceso, n)
    if lugar is None:
        return trabajo, "terminado"
    trabajo["puntos"][lugar], nivel = paso(trabajo["puntos"][lugar], suceso)
    if nivel is None:
        lugar = _abierto(trabajo)
        if lugar is None:
            return trabajo, "terminado"
        trabajo["puntos"][lugar], nivel = paso(trabajo["puntos"][lugar], "abre")
    punto = trabajo["puntos"][lugar]
    return trabajo, ayuda_para(punto, nivel, oracion_de(punto))
