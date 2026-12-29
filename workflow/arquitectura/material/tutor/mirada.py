"""Mirar antes de enviar: ¿la respuesta de Luna revela la corrección de un punto pendiente? (PLAN/1-PROCESO.md,
momento 4). No juzga el tono ni el método.

1. El código busca la forma corregida de cada punto pendiente, del trabajo abierto y de los que están en pausa,
   también separada en sílabas («ca-SAS»), letra por letra («c a s a s», «c.a.s.a.s») o con marcas («**ca**sas»).
2. No es revelar repetir lo que el alumno ya escribió: una forma que aparece en sus mensajes no cuenta. Eso incluye
   citar su oración tal como la escribió.
3. Solo si el código no vio nada, hay un único punto pendiente en el trabajo abierto y es de signos, de concordancia
   o de un análisis: una lectura corta con prompts/mirada.txt. Si esa lectura falla, pasa: el código ya miró.

`quitar` es el último recurso, cuando Luna reescribió y sigue revelando: saca las frases que revelan.
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Callable

from tutor import mesa as M
from tutor import modelo

PROMPT = Path(__file__).resolve().parent / "prompts" / "mirada.txt"
TIPOS_LECTURA = ("signo", "concordancia")
CLASE_LECTURA = "analisis"
PALABRA_SOLA_DESDE = 3  # una palabra corregida de 3 letras o más se busca sola; las cortas («a», «él»), con su vecina
PLAZO_S = 10.0
MAX_SALIDA = 1000
ESQUEMA = {"type": "object", "additionalProperties": False, "required": ["revela", "parte"],
           "properties": {"revela": {"type": "boolean"}, "parte": {"type": "string"}}}
PASA = {"revela": False, "parte": "", "punto": None, "trabajo": None}

MARCAS = "*_`~"                       # se borran: «**ca**sas» es «casas»
UNIONES = "-‐‑–·."                    # dentro de una palabra se saltan: «ca-SAS», «c.a.s.a.s»
ADORNOS = set("«»\"“”'‘’()[]")        # no cuentan al comparar signos
_FICHA = re.compile(rf"\w+(?:[{re.escape(UNIONES)}]\w+)*|[^\w\s]")
_SUELTAS = re.compile(r"(?<!\w)\w(?!\w)(?: \w(?!\w)){2,}")  # tres letras o más separadas por espacios


def _nfc(texto) -> str:
    return unicodedata.normalize("NFC", texto) if isinstance(texto, str) else ""


# --- Fichas: el texto como palabras y signos, sin mayúsculas ni marcas, con su lugar en el original ---------------

def _sin_marcas(texto: str) -> tuple[str, list[int]]:
    lugares = [i for i, c in enumerate(texto) if c not in MARCAS]
    return "".join(texto[i] for i in lugares), lugares


def _forma(trozo: str) -> str:
    return re.sub(rf"[{re.escape(UNIONES)}\s]", "", trozo).lower() if trozo[0].isalnum() else trozo


def _fichas(texto: str, sueltas: bool = False) -> list[tuple[str, int, int]]:
    """[(forma, inicio, fin)] sobre el texto en NFC. Con `sueltas`, solo las letras separadas por espacios, juntas."""
    limpio, lugares = _sin_marcas(_nfc(texto))
    patron = _SUELTAS if sueltas else _FICHA
    fichas = []
    for m in patron.finditer(limpio):
        forma = _forma(m.group())
        if forma not in ADORNOS:
            fichas.append((forma, lugares[m.start()], lugares[m.end() - 1] + 1))
    return fichas


def _formas(texto: str) -> list[str]:
    return [f for f, _, _ in _fichas(texto)]


def _lugar(formas: list[str], aguja: list[str]) -> int:
    for i in range(len(formas) - len(aguja) + 1):
        if formas[i:i + len(aguja)] == aguja:
            return i
    return -1


# --- Paso 1 y 2: el código ------------------------------------------------------------------------------------

def _agujas(punto: dict) -> list[list[str]]:
    """Lo que no puede aparecer: el cambio con una vecina a cada lado y cada palabra nueva larga, sola."""
    escrito, corregido = _formas(punto["fragmento"]), _formas(punto["correccion"])
    if not corregido or corregido == escrito:
        return []
    antes = 0
    while antes < min(len(escrito), len(corregido)) and escrito[antes] == corregido[antes]:
        antes += 1
    despues = 0
    while (despues < min(len(escrito), len(corregido)) - antes
           and escrito[-1 - despues] == corregido[-1 - despues]):
        despues += 1
    agujas = [corregido[max(0, antes - 1):len(corregido) - max(0, despues - 1)]]
    agujas += [[p] for p in corregido[antes:len(corregido) - despues]
               if p[0].isalnum() and len(p) >= PALABRA_SOLA_DESDE and p not in escrito]
    unicas = []
    for aguja in agujas:
        if aguja and aguja not in unicas and _lugar(escrito, aguja) < 0:
            unicas.append(aguja)
    return unicas


def _escritos(escrito, mesa: dict) -> list[str]:
    textos = [escrito] if isinstance(escrito, str) else [e for e in (escrito or []) if isinstance(e, str)]
    trabajos = [mesa["abierto"]] * (mesa["abierto"] is not None) + mesa["pausa"]
    return textos + [t["texto"] for t in trabajos]


def _ya_escrita(aguja: list[str], escritos: list[str]) -> bool:
    for texto in escritos:
        sueltas = [f for f, _, _ in _fichas(texto, sueltas=True)]
        if _lugar(_formas(texto), aguja) >= 0 or (len(aguja) == 1 and aguja[0] in sueltas):
            return True
    return False


def _pendientes(mesa: dict) -> list[tuple[dict, dict]]:
    """(trabajo, punto) de cada punto sin resolver: primero el trabajo abierto, luego la pausa, del más reciente."""
    trabajos = [mesa["abierto"]] * (mesa["abierto"] is not None) + mesa["pausa"][::-1]
    return [(t, p) for t in trabajos for p in t["puntos"] if p["estado"] in M.ABIERTOS]


def _encontrar(respuesta: str, pendientes: list, escritos: list[str]) -> dict | None:
    fichas, sueltas = _fichas(respuesta), _fichas(respuesta, sueltas=True)
    formas, texto = [f for f, _, _ in fichas], _nfc(respuesta)
    for trabajo, punto in pendientes:
        for aguja in _agujas(punto):
            if _ya_escrita(aguja, escritos):
                continue
            i = _lugar(formas, aguja)
            if i >= 0:
                parte = texto[fichas[i][1]:fichas[i + len(aguja) - 1][2]]
            elif len(aguja) == 1 and aguja[0] in [f for f, _, _ in sueltas]:
                _, desde, hasta = next(s for s in sueltas if s[0] == aguja[0])
                parte = texto[desde:hasta]
            else:
                continue
            return {"revela": True, "parte": parte, "punto": punto["n"], "trabajo": trabajo["id"]}
    return None


# --- Paso 3: la lectura corta ---------------------------------------------------------------------------------

def _toca_leer(pendientes: list, mesa: dict) -> tuple[dict, dict] | None:
    abierto = mesa["abierto"]
    del_abierto = [(t, p) for t, p in pendientes if abierto is not None and t["id"] == abierto["id"]]
    if len(del_abierto) != 1:
        return None
    trabajo, punto = del_abierto[0]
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
    """{"revela", "parte", "punto", "trabajo"}. `escrito`: los mensajes del alumno (lista o un texto).

    `parte` son las palabras de la respuesta que revelan; `punto` y `trabajo`, el `n` y el id del trabajo del punto.
    Con `leer=False` solo mira el código (para volver a mirar después de `quitar` sin otra llamada).
    `oracion_de(trabajo, punto)` da la oración del punto para la lectura; si falta, se corta del texto del trabajo.
    """
    m = M.abrir(mesa)
    pendientes = _pendientes(m)
    if not pendientes or not isinstance(respuesta, str) or not respuesta.strip():
        return dict(PASA)
    visto = _encontrar(respuesta, pendientes, _escritos(escrito, m))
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


def _lugares(texto: str, parte: str) -> list[tuple[int, int]]:
    patron = r"\s+".join(re.escape(p) for p in parte.split())
    return [(m.start(), m.end()) for m in re.finditer(patron, texto, flags=re.IGNORECASE)]


def _pregunta(texto: str, frases: list, tocadas: set) -> str:
    """La última pregunta de su respuesta que no revela, o «» si no queda ninguna."""
    preguntas = [f for i, f in enumerate(frases) if i not in tocadas and texto[f[0]:f[1]].rstrip("»”\"')").endswith("?")]
    return texto[preguntas[-1][0]:preguntas[-1][1]] if preguntas else ""


def quitar(respuesta: str, parte: str) -> str:
    """La respuesta sin las frases que contienen `parte`. Si no queda nada útil, o `parte` no se halla, la última
    pregunta de su propia respuesta que no revela; si no hay ninguna, «». Sin `parte`, la respuesta tal cual."""
    texto, parte = _nfc(respuesta), _nfc(parte).strip()
    if not parte:
        return texto
    frases, lugares = _frases(texto), _lugares(texto, parte)
    tocadas = {i for i, (a, b) in enumerate(frases) for x, y in lugares if a < y and x < b}
    if not lugares:
        return _pregunta(texto, frases, set())
    quedan, salida, fin_anterior = [f for i, f in enumerate(frases) if i not in tocadas], "", 0
    for i, (a, b) in enumerate(frases):
        if i not in tocadas:
            salida += (texto[fin_anterior:a] if salida else "") + texto[a:b]
        fin_anterior = b
    if quedan and re.search(r"[^\W\d_]", salida):
        return salida
    return _pregunta(texto, frases, tocadas)
