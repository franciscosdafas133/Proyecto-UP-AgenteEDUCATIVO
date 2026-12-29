"""La herramienta dar_ejercicio (tarea 19) y la clave de los retos durante una herramienta.

Va aparte de herramientas.py y herramientas_trabajo.py para que ninguno pase de 300 líneas. dar_ejercicio abre el
ejercicio como trabajo `reto` en la mesa del turno y devuelve solo lo público. Mientras corre cualquier herramienta,
la mesa del turno lleva la clave de sus retos (buscada por `reto_id`) para comprobar y dar la ayuda que toca; al
terminar se saca, así la mesa que se guarda nunca la tiene (PLAN/2-CONTRATOS.md, «Mesa»).
"""
from __future__ import annotations

from tutor import mesa as M
from tutor import retos

DAR_EJERCICIO = {
    "type": "function",
    "name": "dar_ejercicio",
    "description": ("Da un ejercicio aprobado del banco del curso sobre un tema y lo abre como trabajo en la MESA. "
                    "Devuelve su enunciado y sus opciones (vacías si se responde escribiendo), sin la respuesta, para "
                    "mostrarlos tal cual. No repite los ya dados. Si no hay ejercicios de ese tema, devuelve "
                    "{\"no_hay\": true}."),
    "parameters": {
        "type": "object",
        "properties": {"tema": {"type": "string", "description": (
            "El tema que quiere practicar, con las palabras del estudiante o el nombre del tema.")}},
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
