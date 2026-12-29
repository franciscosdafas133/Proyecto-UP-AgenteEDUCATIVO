"""Las herramientas del trabajo: comprobar_respuesta y siguiente_ayuda (tarea 14), y deshacer (15), con la mesa del
turno que comparten con revisar_texto (herramientas_texto.py, tarea 16).

Van aparte de herramientas.py para que ningún archivo pase de 300 líneas. Cambian la mesa del turno (`Contexto`), no
la que llegó: si el turno falla, la página recibe la de antes. El nivel de cada ayuda lo pone metodo.py; Luna recibe
solo lo que ese nivel permite (PLAN/2-CONTRATOS.md, «Herramientas» y `Ayuda`). La corrección no sale de aquí antes de
la solución, ni en un campo interno: el `Contexto` guarda solo la mesa, qué se tocó, la política y lo ya revisado.

- Un suceso por punto en cada turno: si Luna pide dos veces la ayuda o comprueba dos veces, la segunda recibe la ayuda
  que ya toca sin contar nada; la misma respuesta no se compara dos veces. Corregir sí vale siempre: cierra el punto.
  Abrir el punto siguiente (porque el anterior se cerró) no lo cuenta como tocado, pero en ese turno no sube de nivel.
- Varios puntos en una respuesta se cuentan contra la mesa del inicio del turno: primero lo que no corrige y después
  lo que corrige, para que cerrar uno no cambie la cuenta de otro. Luna recibe una sola Ayuda: la solución que haya que
  dar o, si no, la del punto actual; lo demás queda en la mesa para el turno siguiente.
- Cada turno guarda la mesa del inicio en `antes`. Deshacer vuelve al `antes` que llegó (el inicio del turno anterior)
  y olvida lo contado en este turno; los textos del alumno abiertos desde entonces quedan en pausa. Revierte todo el
  turno anterior, también un acierto: cuándo deshacer lo decide Luna. Tras un deshacer, otro seguido no hace nada.
- Un acierto trae la regla (cita) de lo corregido, sin nada de lo pendiente: el porqué no sale de la memoria de Luna.
- revisar_texto y las versiones nuevas de un texto están en herramientas_texto.py.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from tutor import comprobar, manual, metodo, revisar
from tutor import mesa as M

SUCESO = {"corrige": "corrige", "encuentra": "encuentra", "parcial": "parcial", "no": "fallo"}
MOTIVOS = ("se_trabo", "pide_respuesta")
AVISO_MOTIVO = "«motivo» debe ser se_trabo o pide_respuesta."
AVISO_SIN_PUNTO = "No hay un punto abierto en la MESA: no hay ayuda que dar."


@dataclass
class Contexto:
    """Lo que las herramientas comparten en un turno."""
    mesa: dict
    escrito: list[str]                                  # mensajes del alumno, del último al primero
    fecha: date
    tocados: list = field(default_factory=list)        # (trabajo, n) que ya tuvieron su suceso en este turno
    abiertos: list = field(default_factory=list)       # (trabajo, n) que se abrieron porque otro se cerró
    politicas: list = field(default_factory=list)      # lo que hicieron, para el panel
    revisados: dict = field(default_factory=dict)      # texto del alumno -> lo que recibió Luna
    comparados: dict = field(default_factory=dict)     # respuesta -> lo que recibió Luna
    antes: dict | None = None                           # la mesa del inicio del turno, para deshacer y regenerar
    previo: dict | None = None                          # el `antes` que llegó: el inicio del turno anterior
    subio: bool = False                                 # siguiente_ayuda ya subió un nivel en este turno
    archivo: str = ""                                   # el texto del archivo que adjuntó en este turno (tarea 20)
    pregunta: str = ""                                  # lo último que le dijo EDÜKA: el contexto de su respuesta


def nuevo(actual: dict, escrito: list[str], fecha: date, archivo: str = "") -> Contexto:
    """El contexto del turno. `antes` es la mesa del inicio, aunque el turno no cambie nada."""
    ctx = Contexto(M.guardar(actual), [e for e in reversed(escrito) if isinstance(e, str)], fecha, archivo=archivo)
    ctx.previo, ctx.antes = ctx.mesa["antes"], M.recordar_antes(ctx.mesa)["antes"]
    _poner(ctx, ctx.mesa)
    return ctx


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
    """La mesa nueva, con el `antes` del inicio del turno."""
    nueva = M.guardar(nueva)
    nueva["antes"] = ctx.antes
    ctx.mesa = M.guardar(nueva)


def _cuentas(punto: dict) -> tuple:
    return punto.get("estado"), punto.get("ayudas"), punto.get("fallos")


def _avanzar(ctx: Contexto, trabajo: dict, suceso: str, n: int | None = None):
    """Le cuenta el suceso a metodo.py y guarda el trabajo. El punto del suceso queda tocado; el que se abrió porque
    otro se cerró, abierto. Devuelve la Ayuda."""
    actual = _abierto_de(trabajo)
    blanco = n if n is not None else (actual["n"] if actual else None)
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
        lista = ctx.tocados if p["n"] == blanco else ctx.abiertos
        if (p["n"] == blanco or _cuentas(p) != cuentas.get(p["n"])) and clave not in lista:
            lista.append(clave)
    return ayuda


def _abierto_de(trabajo: dict | None) -> dict | None:
    return next((p for p in trabajo["puntos"] if p["estado"] in M.ABIERTOS), None) if trabajo else None


def _ayuda_actual(trabajo: dict | None):
    """La ayuda que ya toca, sin contar nada: la del nivel dado (o la 1), o "terminado"."""
    punto = _abierto_de(trabajo)
    if punto is None:
        return "terminado"
    return metodo.ayuda_para(punto, min(metodo.MAX_AYUDAS, max(1, punto["ayudas"])), oracion(trabajo, punto))


# --- comprobar_respuesta ----------------------------------------------------------------------------------------

def _contar(ctx: Contexto, puntos: list[dict]) -> list[tuple[str, str, object]]:
    """Cada punto con su suceso, uno por punto en el turno; lo que corrige, al final. [(trabajo, suceso, Ayuda)]."""
    contados = []
    for p in sorted(puntos, key=lambda p: SUCESO.get(p.get("resultado")) == "corrige"):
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


def regla_de(ctx: Contexto, corregidos: list[tuple[str, int]]) -> dict:
    """{"regla": las citas de los puntos que acaba de corregir} para que Luna diga por qué está bien con la regla y no
    de memoria; sin nada de lo que sigue pendiente (metodo.regla_corregida). {} si no hay ninguna."""
    pendientes = [p for t in _trabajos(ctx.mesa) for p in t["puntos"] if p["estado"] in M.ABIERTOS]
    reglas = []
    for id_, n in corregidos:
        punto = next((p for p in (_trabajo(ctx, id_) or {"puntos": []})["puntos"] if p["n"] == n), None)
        regla = metodo.regla_corregida(punto, pendientes) if punto and punto["estado"] == "resuelto" else ""
        reglas += [regla] if regla and regla not in reglas else []
    return {"regla": " ".join(reglas)} if reglas else {}


def _comprobar(ctx: Contexto, respuesta: str, para_leer: dict) -> dict:
    """Comprueba sobre `para_leer` (la mesa, o la mesa con el trabajo de la propuesta abierto) y cuenta en el turno."""
    leido = comprobar.comprobar(respuesta, para_leer, ctx.pregunta)
    contados = _contar(ctx, leido["puntos"])
    for id_, _, _ in contados:   # volvió a un trabajo en pausa que sigue abierto: se retoma
        if (ctx.mesa["abierto"] or {}).get("id") != id_ and _abierto_de(_trabajo(ctx, id_)):
            _poner(ctx, M.retomar(ctx.mesa, id_))
    solucion = next((a for _, _, a in contados if isinstance(a, dict) and a["nivel"] == "solucion"), None)
    if contados:
        ctx.politicas.append(_politica_de(contados))
    corregidos = [(p["trabajo"], p["n"]) for p in leido["puntos"] if p["resultado"] == "corrige"]
    return {"resultado": leido["resultado"], "razon": leido["razon"],
            "siguiente": solucion or _ayuda_actual(ctx.mesa["abierto"]), **regla_de(ctx, corregidos)}


def comprobar_respuesta(args: dict, ctx: Contexto) -> dict:
    respuesta = args.get("respuesta") if isinstance(args.get("respuesta"), str) else ""
    if respuesta.strip() not in ctx.comparados:
        ctx.comparados[respuesta.strip()] = _comprobar(ctx, respuesta, ctx.mesa)
    return ctx.comparados[respuesta.strip()]


# --- siguiente_ayuda --------------------------------------------------------------------------------------------

def siguiente_ayuda(args: dict, ctx: Contexto):
    motivo = args.get("motivo")
    if motivo not in MOTIVOS:
        return {"aviso": AVISO_MOTIVO}
    trabajo = ctx.mesa["abierto"]
    punto = _abierto_de(trabajo)
    if punto is None:
        return {"aviso": AVISO_SIN_PUNTO}
    clave = (trabajo["id"], punto["n"])
    if punto["ayudas"] and (ctx.subio or clave in ctx.tocados or clave in ctx.abiertos):
        return _ayuda_actual(trabajo)   # una sola ayuda nueva por turno, y nunca la de un punto ya cerrado
    # Al abrir un punto se da la ayuda 1 (PLAN/1-PROCESO.md): uno que nunca se mostró empieza por ahí.
    ayuda = _avanzar(ctx, trabajo, motivo if punto["ayudas"] else "abre")
    ctx.subio = ctx.subio or punto["ayudas"] > 0
    ctx.politicas.append("explicar_solucion" if ayuda["nivel"] == "solucion" else "pista")
    return ayuda


def deshacer(args: dict, ctx: Contexto) -> dict:
    if M.deshacible(ctx.previo):
        ctx.antes = {**ctx.antes, "deshecho": True}
    _poner(ctx, M.volver(ctx.mesa, ctx.previo))
    ctx.tocados, ctx.abiertos, ctx.politicas, ctx.revisados, ctx.comparados, ctx.subio = [], [], [], {}, {}, False
    return {"hecho": True, "mesa": M.vista(ctx.mesa)}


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
    for id_, n in ctx.tocados + ctx.abiertos:
        punto = next((p for p in (_trabajo(ctx, id_) or {"puntos": []})["puntos"] if p["n"] == n), None)
        if punto and punto["pagina"] is not None and all(s["pagina"] != punto["pagina"] for s in salida):
            salida.append(_pagina(punto))
    return salida
