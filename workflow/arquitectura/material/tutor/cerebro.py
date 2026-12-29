"""La conversación con Luna: una sola IA entiende, pide datos a las herramientas y responde.

Recibe siempre las mismas instrucciones (prompts/eduka.txt, para aprovechar la caché) y después, en este orden, la
conversación, la MESA y el mensaje: lo variable va al final. Puede pedir herramientas hasta tres veces; en la cuarta
vuelta no se le ofrecen, para que responda. El código no clasifica el mensaje ni agrega instrucciones según el caso.

Lo que se dice a la página (Fuente, páginas y política) sale de lo que hicieron las herramientas en este turno. Las
herramientas cambian la mesa del turno; la mirada ve la del final (un punto resuelto ya no cuenta como pendiente y los
de un texto recién abierto sí), y esa es la que vuelve a la página.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import calendario_curso
from tutor import archivo, herramientas, mesa, mirada, modelo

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
    mesa: dict | None = None                             # la mesa al final del turno
    politicas: list[str] = field(default_factory=list)   # lo que hicieron las herramientas del trabajo
    trabajadas: list[dict] = field(default_factory=list) # páginas de los puntos trabajados en este turno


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


def entrada(messages, actual: dict, nota_archivo: str = "") -> list[dict]:
    """La conversación, la MESA, el archivo de este turno si lo hay (tarea 20, archivo.nota) y el mensaje."""
    historia, mensaje = _partes(messages)
    archivo = [{"role": "developer", "content": nota_archivo}] if nota_archivo else []
    return [*historia, {"role": "developer", "content": "MESA\n" + mesa.vista(actual)}, *archivo,
            modelo.usuario(mensaje)]


def conversar(messages, actual: dict, anotar, fecha: date | None = None, leido: dict | None = None) -> Resultado:
    """Las vueltas con Luna. Un fallo del modelo o del manual sube como uno de FALLOS. `fecha`: la del turno.
    `leido`: el archivo de este turno (archivo.leer); su texto también lo escribió el alumno."""
    pedido, busquedas = entrada(messages, actual, archivo.nota(leido) if leido else ""), []
    texto_archivo = (leido or {}).get("texto") or ""
    del_turno = herramientas.contexto(actual, escrito(messages), fecha or calendario_curso.hoy(), texto_archivo)
    for n in range(MAX_VUELTAS):
        ultima = n == MAX_VUELTAS - 1
        vuelta = modelo.vuelta(INSTRUCCIONES, pedido, None if ultima else herramientas.ofrecer(), uso="cerebro")
        if ultima or not vuelta.llamadas:
            texto = sin_fuente(vuelta.texto)
            if not texto:
                raise SinRespuesta("la última vuelta no trajo texto")
            texto = cuidar(texto, [*pedido, *vuelta.items], herramientas.para_mirar(del_turno.mesa), messages, anotar,
                           texto_archivo)
            texto = herramientas.mostrar_completo(texto, del_turno)
            return Resultado(texto, busquedas, del_turno.mesa, del_turno.politicas,
                             herramientas.trabajo.paginas(del_turno))
        pedido = [*pedido, *vuelta.items]
        for llamada in vuelta.llamadas:
            hecho = herramientas.ejecutar(llamada["nombre"], llamada["args"], del_turno)
            anotar.paso(llamada["nombre"], *herramientas.para_traza(llamada["args"], hecho.para_luna, del_turno))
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


def cuidar(texto: str, pedido: list[dict], actual: dict, messages, anotar, de_archivo: str = "") -> str:
    """Si revela un punto pendiente, Luna reescribe una vez; lo nuevo lo mira solo el código (sin otra lectura). Si
    insiste, o si la reescritura no llegó, se quitan las frases que revelan. Si no se puede saber qué quitar, no se
    envía: sube SinRespuesta. `de_archivo`: el texto del archivo de este turno, que también escribió el alumno."""
    suyo = [*escrito(messages), *([de_archivo] if de_archivo else [])]
    visto = mirada.mirar(texto, actual, suyo, oracion_de=herramientas.trabajo.oracion)
    if not visto["revela"]:
        return texto
    suya = mirada.en_respuesta(texto, visto["parte"])
    anotar.paso("mirada", {"parte": suya}, "revela: reescribe")
    otra = _reescribir(pedido, suya)
    segunda = mirada.mirar(otra, actual, suyo, leer=False, oracion_de=herramientas.trabajo.oracion) if otra else None
    if segunda is not None and not segunda["revela"]:
        return otra
    base, parte = (otra, segunda["parte"]) if segunda is not None else (texto, suya)
    anotar.paso("mirada", {"parte": parte}, "insiste: se quita" if otra else "sin reescritura: se quita")
    quedan = mirada.quitar(base, parte, mesa=actual, escrito=suyo)
    if not quedan.strip() or (not parte and quedan == base):
        raise SinRespuesta("no se pudo quitar lo que revela")
    return quedan


# --- Lo que sale de las herramientas ----------------------------------------------------------------------------

def paginas(busquedas: list[dict], trabajadas: list[dict] = ()) -> list[dict]:
    """Las páginas de los puntos trabajados y luego las encontradas en este turno, sin repetir, en orden."""
    vistas, salida = set(), []
    for b in [{"paginas": list(trabajadas)}, *busquedas]:
        for p in b["paginas"]:
            if p["pagina"] not in vistas:
                vistas.add(p["pagina"])
                salida.append(p)
    return salida


def fuente(halladas: list[dict]) -> str:
    if not halladas:
        return "Fuente: ninguna."
    return "Fuente: material del curso (" + ", ".join(f"p. {p['pagina']}" for p in halladas) + ")."


ORDEN_POLITICA = ("explicar_solucion", "felicitar", "pista", "explicar", "no_tengo_soporte")


def politica(busquedas: list[dict], politicas: list[str] = ()) -> str:
    """De lo que hicieron las herramientas, lo que más pesa: dar la solución, felicitar, dar una pista, explicar
    (buscó y encontró), no_tengo_soporte (buscó y no encontró, o no hubo errores seguros). Si nada, conversar."""
    hechas = set(politicas) | ({"explicar"} if any(b["encontrado"] for b in busquedas) else set())
    hechas |= {"no_tengo_soporte"} if busquedas and "explicar" not in hechas else set()
    return next((p for p in ORDEN_POLITICA if p in hechas), "conversar")


def anotar_explicado(actual: dict, busquedas: list[dict]) -> dict:
    """Cada duda encontrada queda en `explicado` con sus páginas; si ya estaba, pasa al final."""
    nueva = mesa.guardar(actual)
    for b in busquedas:
        if b["encontrado"]:
            nueva["explicado"] = [e for e in nueva["explicado"] if e["duda"] != b["duda"]]
            nueva["explicado"].append({"duda": b["duda"], "paginas": [p["pagina"] for p in b["paginas"]]})
    return mesa.guardar(nueva)
