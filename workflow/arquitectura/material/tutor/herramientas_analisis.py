"""revisar_texto con `pide: analizar` (tarea 18): abre en la MESA un trabajo de clase `analisis` con un solo punto.

Va aparte de herramientas_trabajo.py para que ningún archivo pase de 300 líneas; usa su `Contexto` y sus pasos (la
mesa del turno, la escalera). La respuesta la consigue analisis.py; Luna recibe solo la ayuda 1 del punto, como con
un texto. Lo que puede devolver sigue las formas del contrato: `hay_que_trabajar`, `sin_errores_seguros` con
`tema_no_visto`, `no_se_pudo` y, si el manual no lo trata, `{"encontrado": false}` como `buscar_manual`.

La misma pregunta sobre el mismo texto, con su punto abierto, se retoma con sus cuentas: no se resuelve de nuevo. Dicha
de otra forma también: si un trabajo `analisis` abierto o en pausa tiene ese texto y el tema de la pregunta (la página
que trae `manual.buscar`) es el suyo, se retoma.
"""
from __future__ import annotations

from tutor import analisis
from tutor import herramientas_texto as X
from tutor import herramientas_trabajo as T
from tutor import mesa as M

AVISO_PREGUNTA = "Falta «pregunta»: escribe qué pregunta el estudiante sobre el texto."


def _del_texto(ctx: T.Contexto, texto: str) -> list[dict]:
    return [t for t in T._trabajos(ctx.mesa) if t["clase"] == "analisis" and t["texto"] == texto and T._abierto_de(t)]


def _retomar(ctx: T.Contexto, trabajo: dict | None) -> dict | None:
    if trabajo is None:
        return None
    if (ctx.mesa["abierto"] or {}).get("id") != trabajo["id"]:
        T._poner(ctx, M.retomar(ctx.mesa, trabajo["id"]))
    ctx.politicas.append("pista")
    if T._abierto_de(trabajo)["ayudas"] == 0:
        return {"hay_que_trabajar": True, "ayuda": T._avanzar(ctx, trabajo, "abre")}
    return {"hay_que_trabajar": True, "ayuda": T._ayuda_actual(trabajo)}


def _abrir(ctx: T.Contexto, texto: str, pregunta: str, hecho: dict) -> dict:
    trabajo = {"clase": "analisis", "texto": texto, "pregunta": pregunta, "tema": hecho["tema"],
               "puntos": [hecho["punto"]], **X.de_archivo(ctx, texto)}
    T._poner(ctx, M.abrir_trabajo(ctx.mesa, trabajo))
    ctx.politicas.append("pista")
    return {"hay_que_trabajar": True, "ayuda": T._avanzar(ctx, ctx.mesa["abierto"], "abre")}


def _de_analisis(ctx: T.Contexto, texto: str, pregunta: str, hecho: dict) -> dict:
    if "punto" in hecho:
        return _abrir(ctx, texto, pregunta, hecho)
    if hecho.get("tema_no_visto"):
        ctx.politicas.append("no_tengo_soporte")
        return {"sin_errores_seguros": True, "motivo": "tema_no_visto"}
    if hecho.get("encontrado") is False:
        ctx.politicas.append("no_tengo_soporte")
        return {"encontrado": False}
    return {"no_se_pudo": True}


def analizar(args: dict, ctx: T.Contexto) -> dict:
    """revisar_texto con `pide: analizar`. `texto` ya se comprobó que no está vacío."""
    pregunta = args.get("pregunta").strip() if isinstance(args.get("pregunta"), str) else ""
    if not pregunta:
        return {"aviso": AVISO_PREGUNTA}
    texto = X._ubicar(ctx, args["texto"])
    if texto is None:
        return {"aviso": X.AVISO_NO_ESTA}
    clave = ("analizar", texto, pregunta)
    if clave not in ctx.revisados:
        ctx.revisados[clave] = _resolver(ctx, texto, pregunta)
    return ctx.revisados[clave]


def _resolver(ctx: T.Contexto, texto: str, pregunta: str) -> dict:
    """Retoma el trabajo de esa pregunta (igual, o del mismo tema sobre el mismo texto) o resuelve una nueva."""
    del_texto = _del_texto(ctx, texto)
    igual = _retomar(ctx, next((t for t in del_texto if t["pregunta"] == pregunta), None))
    if igual:
        return igual
    hallada = analisis.teoria(pregunta) if del_texto else None
    mismo = _retomar(ctx, next((t for t in del_texto if hallada and t["tema"] == hallada[0]), None))
    return mismo or _de_analisis(ctx, texto, pregunta,
                                 analisis.resolver_analisis(texto, pregunta, ctx.fecha, hallada=hallada))
