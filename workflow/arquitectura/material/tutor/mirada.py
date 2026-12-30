"""Mirar antes de enviar: ¿la respuesta de Luna revela la corrección de un punto pendiente? (PLAN/1-PROCESO.md,
momento 4). No juzga el tono ni el método.

1 y 2. El código (mirada_codigo.py) busca la corrección de cada punto pendiente, del trabajo abierto y de los que
   están en pausa: el cambio junto a una palabra vecina de su oración, o la palabra corregida en cualquier lugar,
   sola o separada en trozos. Lo que el alumno ya escribió en el chat no cuenta.
   `mirar` no arma ninguna nota: la nota para que Luna reescriba nombra solo `parte` (de su respuesta), nunca la
   corrección.
3. Solo si el código no vio nada, hay un único punto pendiente en el trabajo abierto y es de signos, de concordancia
   o de un análisis: una lectura corta con prompts/mirada.txt. Si esa lectura falla, pasa: el código ya miró.

`quitar` es el último recurso, cuando Luna reescribió y sigue revelando: saca las frases que revelan.
"""
from __future__ import annotations

import math
import re
import unicodedata
from pathlib import Path
from typing import Callable

from tutor import mesa as M
from tutor import mirada_codigo as C
from tutor import modelo

PROMPT = Path(__file__).resolve().parent / "prompts" / "mirada.txt"
TIPOS_LECTURA = ("signo", "concordancia")
CLASE_LECTURA = "analisis"
PLAZO_S = 10.0
MAX_SALIDA = 1000
ESQUEMA = {"type": "object", "additionalProperties": False, "required": ["revela", "parte"],
           "properties": {"revela": {"type": "boolean"}, "parte": {"type": "string"}}}
PASA = {"revela": False, "parte": "", "punto": None, "trabajo": None}
COMILLAS = set("«»\"“”'‘’")


# --- Paso 3: la lectura corta ---------------------------------------------------------------------------------

def _toca_leer(pendientes: list, mesa: dict) -> tuple[dict, dict] | None:
    abierto = mesa["abierto"]
    del_abierto = [(t, p) for t, p in pendientes if abierto is not None and t["id"] == abierto["id"]]
    if len(del_abierto) != 1:
        return None
    trabajo, punto = del_abierto[0]
    if not punto["correccion"].strip():
        return None   # un análisis sin respuesta comprobada (tarea 18): no hay nada que revelar
    return del_abierto[0] if trabajo["clase"] == CLASE_LECTURA or punto["tipo"] in TIPOS_LECTURA else None


def _leer(respuesta: str, trabajo: dict, punto: dict, oracion: str) -> dict:
    escribio = f" (el estudiante escribió «{punto['fragmento']}»)" if punto["fragmento"] else ""
    pedido = (f"Oración del estudiante: «{oracion}»\n"
              f"Corrección que falta descubrir: «{punto['correccion']}»{escribio}\n"
              f"MENSAJE:\n{respuesta}")
    try:
        visto = modelo.objeto(PROMPT.read_text(encoding="utf-8"), [modelo.usuario(pedido)], "mirada", ESQUEMA,
                              uso="mirada", plazo=PLAZO_S, max_salida=MAX_SALIDA)
    except (modelo.SinTiempo, modelo.Limite, modelo.Caida):
        return dict(PASA)
    if visto.get("revela") is not True:
        return dict(PASA)
    parte = visto.get("parte") if isinstance(visto.get("parte"), str) else ""
    return {"revela": True, "parte": parte.strip(), "punto": punto["n"], "trabajo": trabajo["id"]}


def mirar(respuesta: str, mesa, escrito, *, leer: bool = True,
          oracion_de: Callable[[dict, dict], str] | None = None) -> dict:
    """{"revela", "parte", "punto", "trabajo"}. `escrito`: los mensajes del alumno en el chat (lista o un texto).

    `parte` son las palabras de la respuesta que revelan; `punto` y `trabajo`, el `n` y el id del trabajo del punto.
    Con `leer=False` solo mira el código (para volver a mirar sin otra llamada).
    `oracion_de(trabajo, punto)` da la oración del punto para la lectura; si falta, se corta del texto del trabajo
    con `mesa._oracion` (hasta que esté `revisar.oraciones`).
    """
    m = M.abrir(mesa)
    pendientes = C.pendientes(m)
    if not pendientes or not isinstance(respuesta, str) or not respuesta.strip():
        return dict(PASA)
    visto = C.encontrar(respuesta, pendientes, C.escritos(escrito, m))
    if visto is not None:
        return visto
    elegido = _toca_leer(pendientes, m) if leer else None
    if elegido is None:
        return dict(PASA)
    trabajo, punto = elegido
    oracion = oracion_de(trabajo, punto) if oracion_de else M._oracion(trabajo["texto"], punto["inicio"], punto["fin"])
    return _leer(respuesta, trabajo, punto, oracion)


# --- Paso 5: quitar lo que revela -----------------------------------------------------------------------------

def _frases(texto: str) -> list[tuple[int, int]]:
    """Lugar de cada frase: termina en . ! ? … (con sus comillas) antes de un espacio, o en un salto de línea."""
    cortes = {m.end() for m in re.finditer(r"[.!?…]+[»”\"')]*(?=\s|$)", texto)}
    cortes |= {m.start() for m in re.finditer(r"\n", texto)} | {len(texto)}
    frases, desde = [], 0
    for corte in sorted(cortes):
        trozo = texto[desde:corte]
        if trozo.strip():
            inicio = desde + len(trozo) - len(trozo.lstrip())
            frases.append((inicio, inicio + len(trozo.strip())))
        desde = corte
    return frases


def _plano(texto: str) -> tuple[str, list[int]]:
    """El texto sin mayúsculas, sin tildes y con una sola clase de comillas, y de dónde sale cada letra."""
    letras, lugares = [], []
    for i, c in enumerate(texto):
        base = "".join(x for x in unicodedata.normalize("NFD", c.lower()) if not unicodedata.combining(x))
        for x in '"' if c in COMILLAS else base:
            letras.append(x)
            lugares.append(i)
    return "".join(letras), lugares


def _palabras(texto: str) -> set[str]:
    return set(re.findall(r"[^\W_]+", _plano(texto)[0]))


def _tocadas(texto: str, frases: list, parte: str) -> set[int]:
    """Las frases donde está `parte`; si no calza ni normalizada, las que tienen la mitad de sus palabras o más."""
    plano, lugares = _plano(texto)
    patron = r"\s+".join(re.escape(p) for p in _plano(parte)[0].split())
    halladas = [(lugares[m.start()], lugares[m.end() - 1] + 1) for m in re.finditer(patron, plano) if m.end() > m.start()]
    if halladas:
        return {i for i, (a, b) in enumerate(frases) for x, y in halladas if a < y and x < b}
    palabras = _palabras(parte)
    minimo = max(1, math.ceil(len(palabras) / 2))
    return {i for i, (a, b) in enumerate(frases) if len(palabras & _palabras(texto[a:b])) >= minimo}


def _juntar(texto: str, frases: list, tocadas: set) -> str:
    salida, fin_anterior = "", 0
    for i, (a, b) in enumerate(frases):
        if i not in tocadas:
            salida += (texto[fin_anterior:a] if salida else "") + texto[a:b]
        fin_anterior = b
    return salida


def _pregunta(texto: str, frases: list, tocadas: set) -> str:
    """La última pregunta de su respuesta que no revela, o «» si no queda ninguna."""
    preguntas = [f for i, f in enumerate(frases)
                 if i not in tocadas and texto[f[0]:f[1]].rstrip("»”\"')").endswith("?")]
    return texto[preguntas[-1][0]:preguntas[-1][1]] if preguntas else ""


def en_respuesta(respuesta: str, parte: str) -> str:
    """Las frases de la respuesta donde está `parte`, con las palabras de la respuesta (no las de quien la marcó);
    «» si no se encuentra. Así lo que se le dice a Luna sale solo de lo que ella escribió."""
    texto, parte = C.nfc(respuesta), C.nfc(parte).strip()
    if not parte:
        return ""
    frases = _frases(texto)
    return " ".join(texto[a:b] for i, (a, b) in enumerate(frases) if i in _tocadas(texto, frases, parte))


def quitar(respuesta: str, parte: str, mesa=None, escrito=None) -> str:
    """La respuesta sin las frases que revelan: las que contienen `parte` (comparada sin tildes, mayúsculas ni clase
    de comillas) y las que el código marca con `mesa` y `escrito`, como en `mirar`. Si no queda nada útil, la última
    pregunta de su propia respuesta que no revela; si no hay ninguna, «» (cerebro decide). Sin `parte` y sin nada que
    el código marque, la respuesta tal cual."""
    texto, parte = C.nfc(respuesta), C.nfc(parte).strip()
    frases, m = _frases(texto), M.abrir(mesa)
    pendientes, escritos = C.pendientes(m), C.escritos(escrito, m)

    def revela(trozo: str) -> bool:
        return bool(pendientes) and C.encontrar(trozo, pendientes, escritos) is not None

    tocadas = _tocadas(texto, frases, parte) if parte else set()
    tocadas |= {i for i, (a, b) in enumerate(frases) if revela(texto[a:b])}
    if not tocadas:
        return _pregunta(texto, frases, tocadas) if parte else texto
    salida = _juntar(texto, frases, tocadas)
    if re.search(r"[^\W\d_]", salida) and not revela(salida):
        return salida
    return _pregunta(texto, frases, tocadas)
