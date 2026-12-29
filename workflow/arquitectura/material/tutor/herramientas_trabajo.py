"""Las herramientas del trabajo: revisar_texto, comprobar_respuesta y siguiente_ayuda (tarea 14).

Van aparte de herramientas.py para que ningún archivo pase de 300 líneas. Cambian la mesa del turno (`Contexto`), no
la que llegó: si el turno falla, la página recibe la de antes. El nivel de cada ayuda lo pone metodo.py; Luna recibe
solo lo que ese nivel permite (PLAN/2-CONTRATOS.md, «Herramientas» y `Ayuda`). La corrección no sale de aquí antes de
la solución, ni en un campo interno: el `Contexto` guarda solo la mesa, qué se tocó, la política y lo ya revisado.

- Un suceso por punto en cada turno: si Luna pide dos veces la ayuda o comprueba dos veces, la segunda recibe la ayuda
  que ya toca sin contar nada. Corregir sí vale siempre: no suma ni avanza, cierra el punto.
- Antes del primer cambio del turno se guarda la mesa como estaba (`antes`), para deshacer el turno entero (tarea 15).
- Un texto que ya está en la mesa con puntos abiertos no se revisa de nuevo: se retoma, con sus cuentas.
- `pide: analizar` es la tarea 18: hoy devuelve un aviso.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import temas_manual
from tutor import comprobar, manual, metodo, revisar
from tutor import mesa as M

SUCESO = {"corrige": "corrige", "encuentra": "encuentra", "parcial": "parcial", "no": "fallo"}
MOTIVOS = ("se_trabo", "pide_respuesta")
MOTIVOS_SIN_ERRORES = ("duda", "tema_no_visto")
AVISO_TEXTO = "Falta «texto»: copia el texto del estudiante tal cual está en su mensaje."
AVISO_NO_ESTA = "Ese texto no está en lo que escribió el estudiante: cópialo tal cual de su mensaje."
AVISO_PIDE = "«pide» debe ser corregir o analizar."
AVISO_ANALIZAR = "Analizar un texto todavía no está disponible en esta versión: no hay respuesta comprobada."
AVISO_MOTIVO = "«motivo» debe ser se_trabo o pide_respuesta."
AVISO_SIN_PUNTO = "No hay un punto abierto en la MESA: no hay ayuda que dar."


@dataclass
class Contexto:
    """Lo que las herramientas comparten en un turno."""
    mesa: dict
    escrito: list[str]                                  # mensajes del alumno, del último al primero
    fecha: date
    tocados: list = field(default_factory=list)        # (trabajo, n) que ya tuvieron su suceso en este turno
    politicas: list = field(default_factory=list)      # lo que hicieron, para el panel
    revisados: dict = field(default_factory=dict)      # texto del alumno -> lo que recibió Luna
    antes: dict | None = None                           # la mesa del inicio del turno, para deshacer
    ayuda_dada: object = None                           # lo que devolvió siguiente_ayuda en este turno


def nuevo(actual: dict, escrito: list[str], fecha: date) -> Contexto:
    return Contexto(M.guardar(actual), [e for e in reversed(escrito) if isinstance(e, str)], fecha)


# --- La mesa del turno ------------------------------------------------------------------------------------------

def oracion(trabajo: dict, punto: dict) -> str:
    """La oración del texto donde está el punto (revisar.oraciones); el texto entero si no calza."""
    for o in revisar.oraciones(trabajo["texto"]):
        if o["inicio"] <= punto["inicio"] <= o["fin"]:
            return o["texto"]
    return trabajo["texto"].strip()


def _trabajos(m: dict) -> list[dict]:
    return ([m["abierto"]] if m["abierto"] else []) + m["pausa"]


def _trabajo(ctx: Contexto, id_: str) -> dict | None:
    return next((t for t in _trabajos(ctx.mesa) if t["id"] == id_), None)


def _poner(ctx: Contexto, nueva: dict) -> None:
    """La mesa nueva, con el `antes` del inicio del turno (guardado antes del primer cambio)."""
    if ctx.antes is None:
        ctx.antes = M.recordar_antes(ctx.mesa)["antes"]
    nueva = M.guardar(nueva)
    nueva["antes"] = ctx.antes
    ctx.mesa = M.guardar(nueva)


def _cuentas(punto: dict) -> tuple:
    return punto.get("estado"), punto.get("ayudas"), punto.get("fallos")


def _avanzar(ctx: Contexto, trabajo: dict, suceso: str, n: int | None = None):
    """Le cuenta el suceso a metodo.py, guarda el trabajo y anota los puntos que cambiaron. Devuelve la Ayuda."""
    nuevo_, ayuda = metodo.avanzar(trabajo, suceso, n=n, oracion_de=lambda p: oracion(trabajo, p))
    m = M.guardar(ctx.mesa)
    if m["abierto"] and m["abierto"]["id"] == trabajo["id"]:
        m["abierto"] = nuevo_
    else:
        m["pausa"] = [nuevo_ if t["id"] == trabajo["id"] else t for t in m["pausa"]]
    _poner(ctx, m)
    cuentas = {p["n"]: _cuentas(p) for p in trabajo["puntos"]}
    for p in nuevo_["puntos"]:
        clave = (trabajo["id"], p["n"])
        if (_cuentas(p) != cuentas.get(p["n"]) or p["n"] == n) and clave not in ctx.tocados:
            ctx.tocados.append(clave)
    return ayuda


def _abierto_de(trabajo: dict | None) -> dict | None:
    return next((p for p in trabajo["puntos"] if p["estado"] in M.ABIERTOS), None) if trabajo else None


def _ayuda_actual(trabajo: dict | None):
    """La ayuda que ya toca, sin contar nada: la del nivel dado (o la 1), o "terminado"."""
    punto = _abierto_de(trabajo)
    if punto is None:
        return "terminado"
    return metodo.ayuda_para(punto, min(metodo.MAX_AYUDAS, max(1, punto["ayudas"])), oracion(trabajo, punto))


# --- revisar_texto ----------------------------------------------------------------------------------------------

def _ubicar(ctx: Contexto, copiado: str) -> str | None:
    """El texto tal como lo escribió el alumno: en su último mensaje o, si no, en uno anterior."""
    for escrito in ctx.escrito:
        ubicado = revisar.ubicar(escrito, copiado)
        if ubicado:
            return ubicado["texto"]
    return None


def _regla(temas) -> str:
    nombres = [(temas_manual.tema(t) or {}).get("tema") or t for t in (temas or []) if isinstance(t, str)]
    return "Revisado con los temas vistos hasta hoy: " + "; ".join(nombres) + "." if nombres else \
        "Revisado con los temas vistos hasta hoy."


def _abrir(ctx: Contexto, texto: str, hallado: dict) -> dict:
    m = M.abrir_trabajo(ctx.mesa, {"clase": "texto", "texto": texto, "puntos": hallado["puntos"],
                                   "dudosos": hallado.get("dudosos") or 0})
    _poner(ctx, m)
    ctx.politicas.append("pista")
    return {"hay_que_trabajar": True, "ayuda": _avanzar(ctx, ctx.mesa["abierto"], "abre")}


def _ya_en_la_mesa(ctx: Contexto, texto: str) -> dict | None:
    """Si el texto ya es un trabajo con puntos abiertos, se retoma con sus cuentas, sin revisarlo de nuevo."""
    trabajo = next((t for t in _trabajos(ctx.mesa) if t["texto"] == texto and _abierto_de(t)), None)
    if trabajo is None:
        return None
    if ctx.mesa["abierto"] is None or ctx.mesa["abierto"]["id"] != trabajo["id"]:
        _poner(ctx, M.retomar(ctx.mesa, trabajo["id"]))
    ctx.politicas.append("pista")
    if _abierto_de(trabajo)["ayudas"] == 0:
        return {"hay_que_trabajar": True, "ayuda": _avanzar(ctx, trabajo, "abre")}
    return {"hay_que_trabajar": True, "ayuda": _ayuda_actual(trabajo)}


def _de_revision(ctx: Contexto, texto: str, hallado: dict) -> dict:
    if hallado.get("hay_que_trabajar") and hallado.get("puntos"):
        return _abrir(ctx, texto, hallado)
    if hallado.get("bien_escrito"):
        ctx.politicas.append("felicitar")
        return {"bien_escrito": True, "regla": _regla(hallado.get("temas"))}
    if hallado.get("sin_errores_seguros"):
        ctx.politicas.append("no_tengo_soporte")
        motivo = hallado.get("motivo")
        return {"sin_errores_seguros": True, "motivo": motivo if motivo in MOTIVOS_SIN_ERRORES else "duda"}
    return {"no_se_pudo": True}


def revisar_texto(args: dict, ctx: Contexto) -> dict:
    copiado, pide = args.get("texto"), args.get("pide")
    if not isinstance(copiado, str) or not copiado.strip():
        return {"aviso": AVISO_TEXTO}
    if pide == "analizar":
        return {"aviso": AVISO_ANALIZAR}   # tarea 18
    if pide != "corregir":
        return {"aviso": AVISO_PIDE}
    texto = _ubicar(ctx, copiado)
    if texto is None:
        return {"aviso": AVISO_NO_ESTA}
    if texto not in ctx.revisados:
        ctx.revisados[texto] = _ya_en_la_mesa(ctx, texto) or _de_revision(ctx, texto, revisar.revisar(texto, ctx.fecha))
    return ctx.revisados[texto]


# --- comprobar_respuesta ----------------------------------------------------------------------------------------

def _contar(ctx: Contexto, puntos: list[dict]) -> list[tuple[str, str, object]]:
    """Cada punto con su suceso, uno por punto en el turno. [(trabajo, suceso, Ayuda)] de lo que sí contó."""
    contados = []
    for p in puntos:
        suceso, trabajo = SUCESO.get(p.get("resultado")), _trabajo(ctx, p.get("trabajo"))
        if suceso is None or trabajo is None or ((trabajo["id"], p.get("n")) in ctx.tocados and suceso != "corrige"):
            continue
        try:
            contados.append((trabajo["id"], suceso, _avanzar(ctx, trabajo, suceso, n=p["n"])))
        except metodo.PuntoInvalido:
            continue
    return contados


def _politica_de(contados: list) -> str:
    if any(isinstance(a, dict) and a["nivel"] == "solucion" for _, _, a in contados):
        return "explicar_solucion"
    return "felicitar" if any(s == "corrige" for _, s, _ in contados) else "pista"


def comprobar_respuesta(args: dict, ctx: Contexto) -> dict:
    respuesta = args.get("respuesta") if isinstance(args.get("respuesta"), str) else ""
    leido = comprobar.comprobar(respuesta, ctx.mesa)
    contados = _contar(ctx, leido["puntos"])
    for id_, _, _ in contados:   # volvió a un trabajo en pausa que sigue abierto: se retoma
        if (ctx.mesa["abierto"] or {}).get("id") != id_ and _abierto_de(_trabajo(ctx, id_)):
            _poner(ctx, M.retomar(ctx.mesa, id_))
    siguiente = contados[-1][2] if contados else "terminado"
    if siguiente == "terminado":
        siguiente = _ayuda_actual(ctx.mesa["abierto"])
    if contados:
        ctx.politicas.append(_politica_de(contados))
    return {"resultado": leido["resultado"], "razon": leido["razon"], "siguiente": siguiente}


# --- siguiente_ayuda --------------------------------------------------------------------------------------------

def siguiente_ayuda(args: dict, ctx: Contexto):
    motivo = args.get("motivo")
    if motivo not in MOTIVOS:
        return {"aviso": AVISO_MOTIVO}
    if ctx.ayuda_dada is not None:
        return ctx.ayuda_dada   # una sola ayuda nueva por turno
    trabajo = ctx.mesa["abierto"]
    punto = _abierto_de(trabajo)
    if punto is None:
        return {"aviso": AVISO_SIN_PUNTO}
    if (trabajo["id"], punto["n"]) in ctx.tocados:
        ctx.ayuda_dada = _ayuda_actual(trabajo)
        return ctx.ayuda_dada
    # Al abrir un punto se da la ayuda 1 (PLAN/1-PROCESO.md): uno que nunca se mostró empieza por ahí.
    ayuda = _avanzar(ctx, trabajo, "abre" if punto["ayudas"] == 0 else motivo)
    ctx.politicas.append("explicar_solucion" if ayuda["nivel"] == "solucion" else "pista")
    ctx.ayuda_dada = ayuda
    return ayuda


# --- Lo que sale para la página ---------------------------------------------------------------------------------

def _pagina(punto: dict) -> dict:
    """{id, pagina, titulo} de la página del punto, como las de buscar_manual."""
    try:
        hallada = next((p for p in manual.teoria_de([punto["tema"]]) if p["pagina"] == punto["pagina"]), None)
    except (manual.IndiceCaido, manual.TemaDesconocido):
        hallada = None
    return hallada or {"id": f"p{punto['pagina']}", "pagina": punto["pagina"], "titulo": ""}


def paginas(ctx: Contexto) -> list[dict]:
    """Las páginas de los puntos trabajados en este turno, sin repetir."""
    salida = []
    for id_, n in ctx.tocados:
        punto = next((p for p in (_trabajo(ctx, id_) or {"puntos": []})["puntos"] if p["n"] == n), None)
        if punto and punto["pagina"] is not None and all(s["pagina"] != punto["pagina"] for s in salida):
            salida.append(_pagina(punto))
    return salida
