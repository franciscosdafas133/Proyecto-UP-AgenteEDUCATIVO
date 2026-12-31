"""La herramienta dar_ejercicio (tarea 19) y la clave de los retos durante una herramienta.

Va aparte de herramientas.py y herramientas_trabajo.py para que ninguno pase de 300 líneas. dar_ejercicio abre el
ejercicio como trabajo `reto` en la mesa del turno y devuelve solo lo público. Mientras corre cualquier herramienta,
la mesa del turno lleva la clave de sus retos (buscada por `reto_id`) para comprobar y dar la ayuda que toca; al
terminar se saca, así la mesa que se guarda nunca la tiene (PLAN/2-CONTRATOS.md, «Mesa»).
"""
from __future__ import annotations

import ejercicios
from tutor import mesa as M
from tutor import retos

# Qué abarca cada tema, para que Luna traduzca a un tema del banco lo que pide el alumno, como lo diga.
ABARCA = {
    "estructura": "párrafo, idea principal, unidad temática, oración completa, punto y seguido",
    "acentuacion": "tildes, acentos, agudas, graves o llanas, esdrújulas, diptongos, hiatos, tilde diacrítica, "
                   "palabras compuestas",
    "sustantivo": "sustantivos, género y número, plurales",
    "adjetivo": "adjetivos, clases, grados, superlativos, numerales, gentilicios",
    "articulo": "artículos, «el» ante a tónica, contracciones",
    "adverbio": "adverbios",
    "pronombres": "pronombres, relativos como «cuyo», leísmo, laísmo, loísmo",
    "verbo": "verbos, tiempos y modos, conjugación irregular, «haber»",
    "verboides": "gerundio, participio, infinitivo",
    "nexos": "conjunciones, preposiciones, conectores, porque y por qué, sino y si no, dequeísmo y queísmo",
    "coma": "coma, vocativo, enumeraciones",
    "punto-y-coma": "punto y coma, dos puntos",
    "oracion": "oración, proposición, locución, oraciones simples y compuestas",
    "sujeto": "sujeto, núcleo, modificadores, aposición",
    "objetos": "objeto directo e indirecto, predicado",
    "circunstancial": "complemento circunstancial",
    "predicativos": "predicativo subjetivo y objetivo",
    "voz-pasiva": "voz pasiva y activa, «se» impersonal",
    "letras": "ortografía de letras: b y v, c, s y z, g y j, homófonas",
    "correo": "correo electrónico formal",
}
TEMAS = [t for t in ejercicios.TEMAS if t in ABARCA]

DAR_EJERCICIO = {
    "type": "function",
    "name": "dar_ejercicio",
    "description": ("Da un ejercicio aprobado del banco del curso sobre un tema y lo abre como trabajo en la MESA. "
                    "Devuelve su enunciado completo, con la palabra u oración a responder, y sus opciones (vacías si "
                    "se responde escribiendo), sin la respuesta. El sistema muestra el ejercicio completo y tal cual "
                    "debajo de tu mensaje: no lo copies ni lo cuentes con tus palabras; preséntalo en una frase. "
                    "No repite los ya dados. Si no hay ejercicios del tema pedido, devuelve {\"no_hay\": true}."),
    "parameters": {
        "type": "object",
        "properties": {"tema": {"type": "string", "enum": ["", *TEMAS], "description": (
            "El tema del banco que corresponde a lo que quiere practicar, aunque lo escriba con errores o con "
            "otras palabras. Vacío si no nombró ninguno. Temas: "
            + "; ".join(f"{t} = {ABARCA[t]}" for t in TEMAS) + ".")}},
        "required": ["tema"],
        "additionalProperties": False,
    },
    "strict": True,
}
AVISO_TEMA = "Falta «tema»: escribe el tema que quiere practicar."


def dar_ejercicio(args: dict, ctx) -> dict:
    pedido = args.get("tema")
    if not isinstance(pedido, str):
        return {"aviso": AVISO_TEMA}
    item = retos.elegir(pedido, ctx.fecha, ctx.mesa["retos_vistos"])
    if item is None:
        return {"no_hay": True}
    mostrado = retos.mostrar(item)
    m = M.abrir_trabajo(ctx.mesa, retos.trabajo(item, mostrado))
    m["retos_vistos"] = m["retos_vistos"] + [item["id"]]
    m["antes"] = ctx.antes
    ctx.mesa = M.guardar(m)
    # Lo que la respuesta de Luna debe traer: si le falta algo, el código agrega el ejercicio completo.
    ctx.mostrar = [*getattr(ctx, "mostrar", []), {"completo": retos.completo(mostrado),
                                                  "necesario": retos.necesario(item)}]
    return mostrado


def con_clave(hacer, ctx):
    """Corre `hacer()` con la clave de los retos en la mesa del turno y la saca al terminar, aunque falle."""
    if not retos.hay_reto(ctx.mesa):
        return hacer()
    ctx.mesa = retos.con_claves(ctx.mesa)
    try:
        return hacer()
    finally:
        ctx.mesa = retos.sin_claves(ctx.mesa)


def para_mirar(mesa) -> dict:
    """La mesa que ve la mirada: con la clave de los retos pendientes, para que tampoco se revele. No se guarda."""
    return retos.con_claves(mesa) if retos.hay_reto(mesa) else M.guardar(mesa)


def mostrar_completo(texto: str, ctx) -> str:
    """La respuesta de Luna con cada ejercicio dado en el turno: si le falta algo necesario, va completo al final."""
    faltan = retos.falta_mostrar(texto, getattr(ctx, "mostrar", []))
    return "\n\n".join([texto.rstrip(), *faltan]) if faltan else texto


def para_traza(pide, devuelve, ctx) -> tuple:
    """(pide, devuelve) con la clave de los retos tapada: la traza no la guarda, ni en la solución."""
    if not retos.hay_reto(ctx.mesa):
        return pide, devuelve
    return retos.tapar(pide, ctx.mesa), retos.tapar(devuelve, ctx.mesa)
