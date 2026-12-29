"""La conversación con Luna: una sola IA entiende, pide datos a las herramientas y responde.

Recibe siempre las mismas instrucciones (prompts/eduka.txt, para aprovechar la caché) y después, en este orden, la
conversación, la MESA y el mensaje: lo variable va al final. Puede pedir herramientas hasta tres veces; en la cuarta
vuelta no se le ofrecen, para que responda. El código no clasifica el mensaje ni agrega instrucciones según el caso.

Lo que se dice a la página (Fuente, páginas y política) sale de lo que hicieron las herramientas en este turno.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from tutor import herramientas, mesa, mirada, modelo

INSTRUCCIONES = (Path(__file__).resolve().parent / "prompts" / "eduka.txt").read_text(encoding="utf-8")
MAX_VUELTAS = 4
MAX_HISTORIA = 24   # mensajes anteriores que ve Luna
_FUENTE = re.compile(r"^[ \t]*Fuente:.*$", re.IGNORECASE | re.MULTILINE)


class SinRespuesta(Exception):
    """Luna terminó sin escribir nada."""


FALLOS = (modelo.SinTiempo, modelo.Limite, modelo.Caida, SinRespuesta, *herramientas.FALLOS)


@dataclass
class Resultado:
    texto: str                                           # lo que escribió Luna, sin línea Fuente
    busquedas: list[dict] = field(default_factory=list)  # las de este turno, en orden


def sin_fuente(texto: str) -> str:
    """La línea Fuente la pone el sistema: se quita de lo que escribió Luna y de sus respuestas anteriores."""
    return _FUENTE.sub("", texto or "").strip()


def _partes(messages) -> tuple[list[dict], str]:
    """(conversación anterior, último mensaje del alumno). Lo que no es un mensaje de texto se descarta."""
    validos = [{"role": m["role"], "content": m["content"]} for m in (messages if isinstance(messages, list) else [])
               if isinstance(m, dict) and m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str)]
    ultimo = next((i for i in range(len(validos) - 1, -1, -1) if validos[i]["role"] == "user"), None)
    if ultimo is None:
        return validos[-MAX_HISTORIA:], ""
    historia = []
    for m in validos[:ultimo]:
        contenido = sin_fuente(m["content"]) if m["role"] == "assistant" else m["content"]
        if contenido.strip():
            historia.append({"role": m["role"], "content": contenido})
    return historia[-MAX_HISTORIA:], validos[ultimo]["content"]


def entrada(messages, actual: dict) -> list[dict]:
    historia, mensaje = _partes(messages)
    return [*historia, {"role": "developer", "content": "MESA\n" + mesa.vista(actual)}, modelo.usuario(mensaje)]


def conversar(messages, actual: dict, anotar) -> Resultado:
    """Las vueltas con Luna. Un fallo del modelo o del manual sube como uno de FALLOS."""
    pedido, busquedas = entrada(messages, actual), []
    for n in range(MAX_VUELTAS):
        ultima = n == MAX_VUELTAS - 1
        vuelta = modelo.vuelta(INSTRUCCIONES, pedido, None if ultima else herramientas.ofrecer(), uso="cerebro")
        if ultima or not vuelta.llamadas:
            texto = sin_fuente(vuelta.texto)
            if not texto:
                raise SinRespuesta("la última vuelta no trajo texto")
            return Resultado(cuidar(texto, [*pedido, *vuelta.items], actual, messages, anotar), busquedas)
        pedido = [*pedido, *vuelta.items]
        for llamada in vuelta.llamadas:
            hecho = herramientas.ejecutar(llamada["nombre"], llamada["args"])
            anotar.paso(llamada["nombre"], llamada["args"], hecho.para_luna)
            if hecho.busqueda:
                busquedas.append(hecho.busqueda)
            pedido.append(modelo.resultado(llamada["id"], hecho.para_luna))
    raise SinRespuesta("sin vueltas")  # no se llega: la última vuelta siempre devuelve o falla


# --- Mirar antes de enviar (tarea 13) ---------------------------------------------------------------------------

NOTA_REVELA = ("Tu respuesta revela la solución pendiente en esta parte: «{parte}». Reescribe tu respuesta para que el "
               "estudiante llegue solo: sin esa parte ni nada que diga lo mismo de otra forma.")
NOTA_SIN_PARTE = ("Tu respuesta revela la solución pendiente. Reescríbela para que el estudiante llegue solo: sin decir "
                  "qué escribir ni qué cambiar.")
FALLOS_MODELO = (modelo.SinTiempo, modelo.Limite, modelo.Caida)


def escrito(messages) -> list[str]:
    """Lo que escribió el alumno en el chat."""
    return [m["content"] for m in (messages if isinstance(messages, list) else [])
            if isinstance(m, dict) and m.get("role") == "user" and isinstance(m.get("content"), str)]


def _reescribir(pedido: list[dict], suya: str) -> str:
    """Luna reescribe en la misma conversación interna. La nota cita solo frases de SU respuesta, nunca la corrección."""
    nota = {"role": "developer", "content": NOTA_REVELA.format(parte=suya) if suya else NOTA_SIN_PARTE}
    try:
        return sin_fuente(modelo.vuelta(INSTRUCCIONES, [*pedido, nota], None, uso="cerebro").texto)
    except FALLOS_MODELO:
        return ""


def cuidar(texto: str, pedido: list[dict], actual: dict, messages, anotar) -> str:
    """Si revela un punto pendiente, Luna reescribe una vez; lo nuevo lo mira solo el código (sin otra lectura). Si
    insiste, o si la reescritura no llegó, se quitan las frases que revelan. Si no se puede saber qué quitar, no se
    envía: sube SinRespuesta."""
    suyo = escrito(messages)
    visto = mirada.mirar(texto, actual, suyo)
    if not visto["revela"]:
        return texto
    suya = mirada.en_respuesta(texto, visto["parte"])
    anotar.paso("mirada", {"parte": suya}, "revela: reescribe")
    otra = _reescribir(pedido, suya)
    segunda = mirada.mirar(otra, actual, suyo, leer=False) if otra else None
    if segunda is not None and not segunda["revela"]:
        return otra
    base, parte = (otra, segunda["parte"]) if segunda is not None else (texto, suya)
    anotar.paso("mirada", {"parte": parte}, "insiste: se quita" if otra else "sin reescritura: se quita")
    quedan = mirada.quitar(base, parte, mesa=actual, escrito=suyo)
    if not quedan.strip() or (not parte and quedan == base):
        raise SinRespuesta("no se pudo quitar lo que revela")
    return quedan


# --- Lo que sale de las herramientas ----------------------------------------------------------------------------

def paginas(busquedas: list[dict]) -> list[dict]:
    """Las páginas encontradas en este turno, sin repetir, en el orden en que llegaron."""
    vistas, salida = set(), []
    for b in busquedas:
        for p in b["paginas"]:
            if p["pagina"] not in vistas:
                vistas.add(p["pagina"])
                salida.append(p)
    return salida


def fuente(halladas: list[dict]) -> str:
    if not halladas:
        return "Fuente: ninguna."
    return "Fuente: material del curso (" + ", ".join(f"p. {p['pagina']}" for p in halladas) + ")."


def politica(busquedas: list[dict]) -> str:
    """explicar si buscó y encontró; no_tengo_soporte si buscó y no encontró; si no buscó, conversar."""
    if any(b["encontrado"] for b in busquedas):
        return "explicar"
    return "no_tengo_soporte" if busquedas else "conversar"


def anotar_explicado(actual: dict, busquedas: list[dict]) -> dict:
    """Cada duda encontrada queda en `explicado` con sus páginas; si ya estaba, pasa al final."""
    nueva = mesa.guardar(actual)
    for b in busquedas:
        if b["encontrado"]:
            nueva["explicado"] = [e for e in nueva["explicado"] if e["duda"] != b["duda"]]
            nueva["explicado"].append({"duda": b["duda"], "paginas": [p["pagina"] for p in b["paginas"]]})
    return mesa.guardar(nueva)
