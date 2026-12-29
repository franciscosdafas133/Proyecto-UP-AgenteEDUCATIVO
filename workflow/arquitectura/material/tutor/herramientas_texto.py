"""revisar_texto: abrir un texto del alumno como trabajo (tarea 14) y trabajar sus versiones nuevas (tarea 16).

Va aparte de herramientas_trabajo.py (que tiene la mesa del turno y las demás herramientas del trabajo) para que ningún
archivo pase de 300 líneas. Una oración y un párrafo son lo mismo: un trabajo de clase `texto` con un punto por error,
que se trabaja de a uno, en el orden del texto, cada uno con su cuenta (metodo.py).

- Un texto igual al de un trabajo con puntos abiertos no se revisa de nuevo: se retoma, con sus cuentas.
- Una versión nueva de un trabajo (revisar.comparar_versiones: la regla de parecido está en versiones.py) lo reemplaza
  sin pausarlo, con el mismo id. Se revisan solo las oraciones que cambiaron, juntas, en una sola revisión (dos
  lecturas, como siempre); las demás no gastan IA. Un punto que ya no está queda resuelto, uno igual conserva sus
  cuentas y uno nuevo se agrega (versiones.rehacer). Lo corregido se le cuenta a metodo.py y Luna recibe qué corrigió
  (`corrigio`: tipo, lo que estaba y lo que escribió ahora), para reconocérselo; nunca lo pendiente.
  Por eso una oración corregida y pegada entera hace dos lecturas (las de su oración), no cero: es el precio de ver
  también lo nuevo que traiga. Un punto cuya oración desapareció queda resuelto en silencio (no va en `corrigio`).
- Una palabra u oración que ya está tal cual dentro de un texto de la mesa se responde con lo ya revisado, sin abrir
  otro trabajo (_consulta): así Luna puede comprobar lo que pregunta sin juzgarlo de memoria. Varias palabras que son
  solo un trozo poco parecido de una oración del trabajo son otro texto (versiones.pregunta_por): un trabajo con el
  comentario del alumno pegado a su oración no se retoma por cada oración que Luna copie de nuevo (29/12).
- Unas oraciones de un texto de la mesa (no todas), escritas de nuevo, son una versión nueva de ese texto: el texto
  entero con ellas (versiones.reescrita). Antes eran otro texto y el punto que corrigió quedaba pendiente.
- Si lo copiado trae, en sus bordes, un tramo con palabras que no estaba en el texto, la primera vez Luna recibe un
  aviso para copiar solo el texto del estudiante; si lo manda igual en ese turno, se toma entero (lo decide ella).
- Si Luna propone como respuesta (comprobar_respuesta) un texto entero que es una versión nueva, se trabaja igual, y
  Luna recibe la forma de comprobar_respuesta con `corrigio`. Una parte del texto se comprueba como siempre.
- Otro texto se revisa entero y se abre; el trabajo que estaba abierto pasa a la pausa.
- Luna no recibe cuántos dudosos hubo. Si la revisión no se pudo hacer, la mesa queda como estaba.
- `pide: analizar` (tarea 18) lo atiende herramientas_analisis.py: abre un trabajo `analisis`.
"""
from __future__ import annotations

import temas_manual
from tutor import mesa as M
from tutor import metodo, revisar, versiones
from tutor.archivo import MARCA as MARCA_ARCHIVO
from tutor.herramientas_trabajo import (Contexto, _abierto_de, _avanzar, _ayuda_actual, _contar, _politica_de, _poner,
                                        _trabajos)
from tutor.herramientas_trabajo import comprobar_respuesta as _comprobar_respuesta

MOTIVOS_SIN_ERRORES = ("duda", "tema_no_visto")
AVISO_TEXTO = "Falta «texto»: copia el texto del estudiante tal cual está en su mensaje."
AVISO_NO_ESTA = "Ese texto no está en lo que escribió el estudiante: cópialo tal cual de su mensaje."
AVISO_PIDE = "«pide» debe ser corregir o analizar."
AVISO_SOBRA = ("Lo copiado trae, al inicio o al final, algo que no estaba en su texto: «{}». Copia solo el texto del "
               "estudiante, sin saludo ni pedido. Si eso también es parte de su texto, vuelve a mandarlo igual.")


def _ubicar(ctx: Contexto, copiado: str) -> str | None:
    """El texto tal como lo escribió el alumno: en su último mensaje, en uno anterior o en su archivo (el de este
    turno o el de un trabajo de la mesa, tarea 20). «ARCHIVO» es el archivo entero, sin que Luna lo copie; sin archivo,
    no está."""
    if copiado.strip() == MARCA_ARCHIVO:
        return ctx.archivo or None
    for escrito in [*ctx.escrito, *([ctx.archivo] if ctx.archivo else [])]:
        ubicado = revisar.ubicar(escrito, copiado)
        if ubicado:
            return ubicado["texto"]
    return None


def _regla(temas) -> str:
    nombres = [(temas_manual.tema(t) or {}).get("tema") or t for t in (temas or []) if isinstance(t, str)]
    return "Revisado con los temas vistos hasta hoy: " + "; ".join(nombres) + "." if nombres else \
        "Revisado con los temas vistos hasta hoy."


def de_archivo(ctx: Contexto, texto: str) -> dict:
    """{"archivo": texto del archivo} si `texto` sale de él: el trabajo lo guarda para los turnos siguientes."""
    return {"archivo": ctx.archivo} if ctx.archivo and texto in ctx.archivo else {}


def _abrir(ctx: Contexto, texto: str, hallado: dict) -> dict:
    m = M.abrir_trabajo(ctx.mesa, {"clase": "texto", "texto": texto, "puntos": hallado["puntos"],
                                   "dudosos": hallado.get("dudosos") or 0, **de_archivo(ctx, texto)})
    _poner(ctx, m)
    ctx.politicas.append("pista")
    return {"hay_que_trabajar": True, "revisado": texto, "errores": _cuantos(hallado["puntos"]),
            "ayuda": _avanzar(ctx, ctx.mesa["abierto"], "abre")}


def _cuantos(puntos: list[dict]) -> dict:
    """Cuántos errores confirmados hay y de qué tipo, nunca cuáles (29/12: sin el número, Luna decía «un detalle de
    tilde» cuando eran dos). Lo mismo que dice la vista de la mesa en los turnos siguientes."""
    tipos: dict[str, int] = {}
    for p in puntos:
        tipos[p["tipo"]] = tipos.get(p["tipo"], 0) + 1
    return {"total": len(puntos), "por_tipo": tipos}


def _retomar(ctx: Contexto, trabajo: dict) -> dict:
    """El trabajo con puntos abiertos vuelve a estar abierto, con sus cuentas, y Luna recibe la ayuda que toca y
    cuántos errores quedan (nunca cuáles), como al abrirlo."""
    if ctx.mesa["abierto"] is None or ctx.mesa["abierto"]["id"] != trabajo["id"]:
        _poner(ctx, M.retomar(ctx.mesa, trabajo["id"]))
    ctx.politicas.append("pista")
    errores = _cuantos([p for p in trabajo["puntos"] if p["estado"] in M.ABIERTOS])
    if _abierto_de(trabajo)["ayudas"] == 0:
        return {"hay_que_trabajar": True, "errores": errores, "ayuda": _avanzar(ctx, trabajo, "abre")}
    return {"hay_que_trabajar": True, "errores": errores, "ayuda": _ayuda_actual(trabajo)}


def _ya_en_la_mesa(ctx: Contexto, texto: str) -> dict | None:
    """Si el texto ya es un trabajo de clase texto con puntos abiertos, se retoma con sus cuentas, sin revisarlo de nuevo."""
    trabajo = next((t for t in _trabajos(ctx.mesa) if t["clase"] == "texto" and t["texto"] == texto and _abierto_de(t)),
                   None)   # un análisis de la misma oración no es este trabajo: corregirla se revisa (revisión R1)
    return _retomar(ctx, trabajo) if trabajo else None


def _de_revision(ctx: Contexto, texto: str, hallado: dict) -> dict:
    if hallado.get("hay_que_trabajar") and hallado.get("puntos"):
        return _abrir(ctx, texto, hallado)
    if hallado.get("bien_escrito"):
        ctx.politicas.append("felicitar")
        return {"bien_escrito": True, "revisado": texto, "regla": _regla(hallado.get("temas"))}
    if hallado.get("sin_errores_seguros"):
        ctx.politicas.append("no_tengo_soporte")
        motivo = hallado.get("motivo")
        return {"sin_errores_seguros": True, "revisado": texto,
                "motivo": motivo if motivo in MOTIVOS_SIN_ERRORES else "duda"}
    return {"no_se_pudo": True, "revisado": texto}


# --- Una versión nueva ------------------------------------------------------------------------------------------

def _version_de(ctx: Contexto, texto: str) -> tuple[dict, dict] | None:
    """(trabajo, versión) del primer texto de la mesa del que `texto` es una versión: el abierto y luego la pausa,
    del más reciente al más viejo. Si Luna ya mandó este texto con lo que sobraba en sus bordes, va entero."""
    abierto, con_bordes = [ctx.mesa["abierto"]] if ctx.mesa["abierto"] else [], ("sobra", texto) in ctx.revisados
    for trabajo in abierto + ctx.mesa["pausa"][::-1]:
        version = revisar.comparar_versiones(trabajo["texto"], texto, con_bordes) if trabajo["clase"] == "texto" \
            else None
        if version:
            return trabajo, version
    return None


def _toca(p: dict, inicio: int, fin: int) -> bool:
    return p["inicio"] < fin and inicio < p["fin"] or (p["inicio"] == p["fin"] and inicio <= p["inicio"] <= fin)


def _consulta(ctx: Contexto, texto: str) -> dict | None:
    """Una palabra u oración que está tal cual dentro de un texto de la mesa (pregunta si está bien): se responde con
    lo ya revisado, sin otra revisión ni otro trabajo. Si toca un punto abierto, se retoma ese trabajo con la ayuda que
    toca (nunca dice cuál); si no toca ninguno, está bien o, si la revisión de ese texto dudó, no hay nada seguro. Si
    toca un punto ya cerrado, None: se revisa como siempre."""
    for trabajo in (t for t in _trabajos(ctx.mesa) if t["clase"] == "texto"):
        lugares = [lugar for lugar in versiones.dentro(trabajo["texto"], texto)
                   if versiones.pregunta_por(trabajo["texto"], texto, lugar)]
        tocados = [p for p in trabajo["puntos"] if any(_toca(p, *lugar) for lugar in lugares)]
        if any(p["estado"] in M.ABIERTOS for p in tocados):
            return _retomar(ctx, trabajo)
        if not lugares or tocados:
            continue
        if trabajo["dudosos"]:
            ctx.politicas.append("no_tengo_soporte")
            return {"sin_errores_seguros": True, "motivo": "duda"}
        ctx.politicas.append("felicitar")
        return {"bien_escrito": True, "regla": _regla(None)}
    return None


def _parte_de(ctx: Contexto, texto: str) -> tuple[dict, dict] | None:
    """(trabajo, versión) si `texto` son oraciones de un texto de la mesa escritas de nuevo: la versión es el texto
    entero con ellas (versiones.reescrita). Lo que sobra en sus bordes se pregunta como en una versión."""
    abierto, con_bordes = [ctx.mesa["abierto"]] if ctx.mesa["abierto"] else [], ("sobra", texto) in ctx.revisados
    for trabajo in (t for t in abierto + ctx.mesa["pausa"][::-1] if t["clase"] == "texto"):
        parte = versiones.reescrita(trabajo["texto"], texto, con_bordes)
        version = revisar.comparar_versiones(trabajo["texto"], parte["texto"], True) if parte else None
        if version:
            return trabajo, {**version, "sobra": parte["sobra"]}
    return None


def _para_luna(corrigio: list[dict], trabajo: dict) -> list[dict]:
    """Qué corrigió, con la regla de cada punto para decir por qué está bien (sin nada de lo pendiente). Si lo que
    escribió ahora pisa un punto que sigue abierto, solo el tipo (no adelanta nada)."""
    abiertos = [p for p in trabajo["puntos"] if p["estado"] in M.ABIERTOS]
    salida = []
    for c in corrigio:
        if any(p["inicio"] < c["fin"] and c["inicio"] < p["fin"] for p in abiertos):
            salida.append({"tipo": c["tipo"]})
            continue
        regla = metodo.regla_corregida({"cita": c.get("cita")}, abiertos)
        salida.append({**{k: c[k] for k in ("tipo", "antes", "ahora")}, **({"regla": regla} if regla else {})})
    return salida


def _quedo_bien(trabajo: dict, hallado: dict) -> bool:
    """Sin puntos abiertos, sin dudas y sin un error que siga escrito (uno explicado que no cambió)."""
    escrito = all(trabajo["texto"][p["inicio"]:p["fin"]].strip() == p["correccion"].strip() for p in trabajo["puntos"])
    return escrito and not trabajo["dudosos"] and not hallado.get("sin_errores_seguros")


def _cerrar(ctx: Contexto, trabajo: dict, hallado: dict, contados: list, corrigio: list[dict]) -> dict:
    """Lo que recibe Luna tras la versión nueva: la ayuda del punto que sigue o, si no queda ninguno, cómo quedó."""
    extra = {"corrigio": _para_luna(corrigio, trabajo)} if corrigio else {}
    if contados:
        ctx.politicas.append(_politica_de(contados))
    solucion = next((a for _, _, a in contados if isinstance(a, dict) and a["nivel"] == "solucion"), None)
    actual = _abierto_de(trabajo)
    if solucion is not None or actual is not None:
        ctx.politicas.append("pista")
        if solucion is None:
            solucion = _avanzar(ctx, trabajo, "abre") if actual["ayudas"] == 0 else _ayuda_actual(trabajo)
        return {"hay_que_trabajar": True, "ayuda": solucion, **extra}
    if _quedo_bien(trabajo, hallado):
        ctx.politicas.append("felicitar")
        return {"bien_escrito": True, "regla": _regla(hallado.get("temas")), **extra}
    ctx.politicas.append("no_tengo_soporte")
    motivo = hallado.get("motivo") if hallado.get("motivo") in MOTIVOS_SIN_ERRORES else "duda"
    return {"sin_errores_seguros": True, "motivo": motivo, **extra}


def _nueva_version(ctx: Contexto, trabajo: dict, version: dict) -> dict | None:
    """Reemplaza el trabajo por su versión nueva. None si no cambió ninguna oración y no queda nada abierto."""
    cambiadas = [o for o in version["oraciones"] if o["cambio"]]
    if not cambiadas:
        return _retomar(ctx, trabajo) if _abierto_de(trabajo) else None
    junto, desde = versiones.juntar(cambiadas)
    hallado = revisar.revisar(junto, ctx.fecha)
    if not any(hallado.get(k) for k in ("hay_que_trabajar", "bien_escrito", "sin_errores_seguros")):
        return {"no_se_pudo": True}
    nuevos, perdido = versiones.a_la_version(hallado.get("puntos") or [], cambiadas, desde, version["texto"])
    dudosos = (hallado.get("dudosos") or 0) + perdido
    segura = not dudosos and bool(hallado.get("hay_que_trabajar") or hallado.get("bien_escrito"))
    hecho = versiones.rehacer(trabajo, version, nuevos, segura)
    _poner(ctx, M.reemplazar(ctx.mesa, {**hecho["trabajo"], "dudosos": trabajo["dudosos"] + dudosos}))
    contados = _contar(ctx, [{"trabajo": trabajo["id"], "n": n, "resultado": r} for n, r in hecho["sucesos"]])
    return _cerrar(ctx, ctx.mesa["abierto"], hallado, contados, hecho["corrigio"])


def revisar_texto(args: dict, ctx: Contexto) -> dict:
    copiado, pide = args.get("texto"), args.get("pide")
    if not isinstance(copiado, str) or not copiado.strip():
        return {"aviso": AVISO_TEXTO}
    if pide == "analizar":
        from tutor.herramientas_analisis import analizar   # tarea 18; importa herramientas_trabajo, por eso va aquí
        return analizar(args, ctx)
    if pide != "corregir":
        return {"aviso": AVISO_PIDE}
    texto = _ubicar(ctx, copiado)
    if texto is None:
        return {"aviso": AVISO_NO_ESTA}
    if texto not in ctx.revisados:
        hecho = _ya_en_la_mesa(ctx, texto) or _consulta(ctx, texto)
        if hecho is None:
            version = _version_de(ctx, texto) or _parte_de(ctx, texto)
            if version and version[1]["sobra"]:   # la primera vez se pregunta; si lo manda igual, va entero
                ctx.revisados[("sobra", texto)] = True
                return {"aviso": AVISO_SOBRA.format(" / ".join(version[1]["sobra"]))}
            hecho = _nueva_version(ctx, *version) if version else None
        ctx.revisados[texto] = hecho or _de_revision(ctx, texto, revisar.revisar(texto, ctx.fecha))
    return ctx.revisados[texto]


# --- comprobar_respuesta con una versión entera -----------------------------------------------------------------

def _como_respuesta(ctx: Contexto, hecho: dict) -> dict:
    """Lo que hizo la versión nueva, en la forma de comprobar_respuesta."""
    if hecho.get("no_se_pudo"):
        return {"resultado": "no_se_pudo", "razon": "ninguna", "siguiente": _ayuda_actual(ctx.mesa["abierto"])}
    extra = {"corrigio": hecho["corrigio"]} if hecho.get("corrigio") else {}
    return {"resultado": "corrige" if extra else "no", "razon": "ninguna",
            "siguiente": hecho["ayuda"] if hecho.get("hay_que_trabajar") else "terminado", **extra}


def comprobar_respuesta(args: dict, ctx: Contexto) -> dict:
    """Si lo propuesto es un texto entero de la mesa escrito de nuevo, es una versión nueva; si no, se comprueba."""
    respuesta = args.get("respuesta") if isinstance(args.get("respuesta"), str) else ""
    texto = _ubicar(ctx, respuesta) if respuesta.strip() and respuesta.strip() not in ctx.comparados else None
    hallado = _version_de(ctx, texto) if texto else None
    if hallado and not hallado[1]["sobra"] and hallado[0]["texto"] != hallado[1]["texto"]:
        hecho = ctx.revisados.get(texto) or _nueva_version(ctx, *hallado)
        if hecho:
            ctx.revisados[texto] = hecho
            ctx.comparados[respuesta.strip()] = _como_respuesta(ctx, hecho)
    return _comprobar_respuesta(args, ctx)
