"""Las herramientas que Luna puede pedir: su definición y su ejecución. Contrato en PLAN/2-CONTRATOS.md («Herramientas»).

Hoy existen buscar_manual; desde la tarea 14, revisar_texto, comprobar_respuesta y siguiente_ayuda, y desde la 15,
deshacer (su ejecución está en herramientas_trabajo.py; la de revisar_texto, con las versiones nuevas de la tarea 16,
en herramientas_texto.py). Cada herramienta se describe por lo que hace, no por frases
que la activen. Lo que vuelve a Luna sigue la forma del contrato; lo demás (páginas completas, si hubo búsqueda) queda
para el código. Las del trabajo cambian la mesa del turno, que viaja en un `Contexto`.

Tarea 21: consultar_rae trae la definición de la RAE (responder_pluma.consulta_rae); sin respuesta, `no_se_pudo` y
ninguna definición. Si una herramienta falla (la IA, el índice o la RAE), Luna recibe {"no_se_pudo": true} y la mesa
del turno queda como antes de esa herramienta: no se cuenta nada a medias.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass

import responder_pluma as RP
from tutor import herramientas_retos as retos
from tutor import herramientas_texto as texto
from tutor import herramientas_trabajo as trabajo
from tutor import manual, modelo

BUSCAR_MANUAL = {
    "type": "function",
    "name": "buscar_manual",
    "description": ("Trae la teoría del manual del curso sobre una duda general: página, título y texto. No trae la "
                    "respuesta sobre una oración concreta del estudiante. Si el manual no trata esa duda, devuelve "
                    "{\"encontrado\": false}."),
    "parameters": {
        "type": "object",
        "properties": {"duda": {"type": "string", "description": (
            "La duda completa y clara, escrita para que se entienda sola, sin depender de la conversación.")}},
        "required": ["duda"],
        "additionalProperties": False,
    },
    "strict": True,
}
REVISAR_TEXTO = {
    "type": "function",
    "name": "revisar_texto",
    "description": ("Abre en la MESA un ejercicio sobre una oración o un texto del estudiante, con lo visto del curso "
                    "hasta hoy, y trae la ayuda que toca. Sirve para corregirlo (sus errores) o para analizarlo "
                    "(identificar una parte, una función o la clase de una palabra). Al corregir: si está bien "
                    "escrito, dice con qué se revisó; si no hay errores seguros, lo dice sin afirmar que está bien ni "
                    "mal; si es una versión nueva de un texto de la MESA, la reemplaza, revisa solo lo que cambió y "
                    "devuelve también qué corrigió (corrigio). También sirve para saber si una palabra u oración por "
                    "la que pregunta está bien escrita: copia solo ese fragmento; si ya es parte de un texto de la "
                    "MESA, responde con lo ya revisado y no abre otro ejercicio."),
    "parameters": {
        "type": "object",
        "properties": {
            "texto": {"type": "string", "description": (
                "El texto del estudiante copiado tal cual de su mensaje, sin corregir nada ni agregar comillas.")},
            "pide": {"type": "string", "enum": ["corregir", "analizar"], "description": (
                "corregir: buscar sus errores; también para saber si algo está bien escrito. analizar: responder "
                "una pregunta sobre el texto, como identificar una parte, una función o la clase de una palabra.")},
            "pregunta": {"type": ["string", "null"], "description": (
                "Si pide analizar, la pregunta sobre el texto; si no, null.")},
        },
        "required": ["texto", "pide", "pregunta"],
        "additionalProperties": False,
    },
    "strict": True,
}
COMPROBAR_RESPUESTA = {
    "type": "function",
    "name": "comprobar_respuesta",
    "description": ("Comprueba si lo que propone el estudiante resuelve el punto abierto de la MESA, cuenta lo que "
                    "pasó y devuelve el resultado, si su razón es correcta y la ayuda que toca, o terminado."),
    "parameters": {
        "type": "object",
        "properties": {"respuesta": {"type": "string", "description": (
            "Solo lo que el estudiante propone como respuesta, copiado de su mensaje.")}},
        "required": ["respuesta"],
        "additionalProperties": False,
    },
    "strict": True,
}
SIGUIENTE_AYUDA = {
    "type": "function",
    "name": "siguiente_ayuda",
    "description": ("Da la ayuda siguiente del punto abierto de la MESA. El nivel lo pone el sistema según lo que ya "
                    "se dio."),
    "parameters": {
        "type": "object",
        "properties": {"motivo": {"type": "string", "enum": list(trabajo.MOTIVOS), "description": (
            "se_trabo: no sabe cómo seguir. pide_respuesta: pide que le den la respuesta.")}},
        "required": ["motivo"],
        "additionalProperties": False,
    },
    "strict": True,
}
DESHACER = {
    "type": "function",
    "name": "deshacer",
    "description": ("Deshace lo que se anotó en la MESA con el mensaje anterior del estudiante y con este: las ayudas, "
                    "fallos y puntos vuelven a como estaban antes. Un texto suyo que se abrió en ese tiempo no se "
                    "borra: queda en pausa. Devuelve {\"hecho\": true} y la MESA como quedó."),
    "parameters": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    "strict": True,
}
CONSULTAR_RAE = {
    "type": "function",
    "name": "consultar_rae",
    "description": ("Trae del diccionario de la RAE los significados de una palabra y su categoría. No trata la "
                    "teoría del curso ni revisa textos. Si la RAE no responde o no tiene la palabra, devuelve "
                    "{\"no_se_pudo\": true}."),
    "parameters": {
        "type": "object",
        "properties": {"palabra": {"type": "string", "description": "Una sola palabra, como se escribe."}},
        "required": ["palabra"],
        "additionalProperties": False,
    },
    "strict": True,
}
DEFINICIONES = [BUSCAR_MANUAL, REVISAR_TEXTO, COMPROBAR_RESPUESTA, SIGUIENTE_AYUDA, DESHACER, retos.DAR_EJERCICIO,
                CONSULTAR_RAE]
# Una herramienta que no pudo trabajar: Luna recibe no_se_pudo y el turno sigue (tarea 21).
FALLOS = (modelo.SinTiempo, modelo.Limite, modelo.Caida, manual.IndiceCaido, manual.TemaDesconocido)
NO_SE_PUDO = {"no_se_pudo": True}


@dataclass
class Hecho:
    """Lo que hizo una herramienta: `para_luna` va como resultado; `busqueda` solo si se buscó en el manual."""
    para_luna: object
    busqueda: dict | None = None   # {"duda", "encontrado", "paginas": [páginas completas de manual.buscar]}


def ofrecer() -> list[dict]:
    return [dict(d) for d in DEFINICIONES]


def _buscar_manual(args: dict) -> Hecho:
    duda = args.get("duda")
    if not isinstance(duda, str) or not duda.strip():
        return Hecho({"aviso": "Falta «duda»: escribe la duda completa y clara."})
    duda = duda.strip()
    hallado = manual.buscar(duda)   # IndiceCaido sube y sale no_se_pudo: no se puede decir que el manual no lo trata
    if not hallado.get("encontrado") or not hallado.get("paginas"):
        return Hecho({"encontrado": False}, {"duda": duda, "encontrado": False, "paginas": []})
    paginas = hallado["paginas"]
    return Hecho([{"pagina": p["pagina"], "titulo": p["titulo"], "texto": p["texto"]} for p in paginas],
                 {"duda": duda, "encontrado": True, "paginas": paginas})


def _consultar_rae(args: dict, contexto) -> Hecho:
    palabra = args.get("palabra")
    if not isinstance(palabra, str) or not palabra.strip():
        return Hecho({"aviso": "Falta «palabra»."})
    try:
        definicion = RP.consulta_rae(palabra.strip())
    except Exception:   # noqa: BLE001 - la RAE caída no tumba el turno: no hay definición
        definicion = ""
    if not isinstance(definicion, str) or not definicion.strip():
        return Hecho(dict(NO_SE_PUDO))
    contexto.politicas.append("citar_rae")
    return Hecho({"definicion": definicion})


def _del_trabajo(funcion):
    return lambda args, contexto: Hecho(funcion(args, contexto))


Contexto, contexto = trabajo.Contexto, trabajo.nuevo
EJECUTAR = {"buscar_manual": lambda args, contexto: _buscar_manual(args),
            "revisar_texto": _del_trabajo(texto.revisar_texto),
            "comprobar_respuesta": _del_trabajo(texto.comprobar_respuesta),
            "siguiente_ayuda": _del_trabajo(trabajo.siguiente_ayuda),
            "deshacer": _del_trabajo(trabajo.deshacer),
            "dar_ejercicio": _del_trabajo(retos.dar_ejercicio),
            "consultar_rae": _consultar_rae}
para_mirar = retos.para_mirar   # la mirada ve la clave de un reto pendiente; la mesa guardada, nunca
mostrar_completo = retos.mostrar_completo   # el enunciado de un ejercicio dado va completo y tal cual
para_traza = retos.para_traza   # la clave de un reto no se anota en la traza


def ejecutar(nombre: str, args: dict, contexto: Contexto) -> Hecho:
    """Ejecuta la herramienta pedida sobre la mesa del turno. Una que no existe devuelve un aviso a Luna, sin fallar."""
    if nombre not in EJECUTAR:
        return Hecho({"aviso": f"La herramienta «{nombre}» no existe. Puedes usar: {', '.join(EJECUTAR)}."})
    respaldo = copy.deepcopy(vars(contexto))
    try:
        # Mientras corre, la mesa del turno lleva la clave de sus retos (tarea 19); al terminar se saca.
        return retos.con_clave(lambda: EJECUTAR[nombre](args if isinstance(args, dict) else {}, contexto), contexto)
    except FALLOS:
        vars(contexto).clear()
        vars(contexto).update(respaldo)
        return Hecho(dict(NO_SE_PUDO))
