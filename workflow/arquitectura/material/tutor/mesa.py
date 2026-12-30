"""La mesa de trabajo: el estado del tutor que viaja en prueba["tutor"].

Forma en PLAN/2-CONTRATOS.md («Mesa»). Aquí solo se abre, se guarda, se recorta y se muestra; no se decide cuándo dar
una ayuda ni se llama a nadie. Cada función devuelve una mesa nueva y no toca la que recibe.
"""
from __future__ import annotations

import uuid

VERSION = 1
MAX_PAUSA, MAX_EXPLICADO, MAX_RETOS = 3, 6, 30
CLASES = ("texto", "analisis", "reto")
TIPOS = ("tilde", "signo", "concordancia", "otro", "respuesta")
ESTADOS = ("pendiente", "encontrado", "resuelto", "explicado")
ABIERTOS = ("pendiente", "encontrado")
MAX_AYUDAS, MAX_FALLOS = 3, 2
MAX_ALTERNATIVAS = 3   # correcciones alternativas de un punto
MAX_ARCHIVO = 6000   # letras del texto de un archivo adjunto que se guardan en su trabajo (tarea 20)


def vacia() -> dict:
    return {"version": VERSION, "abierto": None, "pausa": [], "antes": None, "explicado": [], "retos_vistos": []}


# --- Abrir: lo que no se entiende se descarta ------------------------------------------------------------------

def _entero(valor, defecto: int = 0) -> int:
    return valor if isinstance(valor, int) and not isinstance(valor, bool) else defecto


def _texto(valor) -> str:
    return valor if isinstance(valor, str) else ""


def _lista(valor) -> list:
    return valor if isinstance(valor, list) else []


def _punto(crudo) -> dict | None:
    if not isinstance(crudo, dict) or crudo.get("tipo") not in TIPOS or _entero(crudo.get("n"), -1) < 0:
        return None
    pagina = crudo.get("pagina")
    return {"n": crudo["n"], "tipo": crudo["tipo"], "tema": _texto(crudo.get("tema")),
            "inicio": max(0, _entero(crudo.get("inicio"))), "fin": max(0, _entero(crudo.get("fin"))),
            "fragmento": _texto(crudo.get("fragmento")), "correccion": _texto(crudo.get("correccion")),
            "cita": _texto(crudo.get("cita")), "pagina": _entero(pagina, None) if pagina is not None else None,
            "por_que": _texto(crudo.get("por_que")),
            "estado": crudo.get("estado") if crudo.get("estado") in ESTADOS else "pendiente",
            "ayudas": min(MAX_AYUDAS, max(0, _entero(crudo.get("ayudas")))),
            "fallos": min(MAX_FALLOS, max(0, _entero(crudo.get("fallos")))),
            **_alternativas(crudo)}


def _alternativas(crudo: dict) -> dict:
    """Otras correcciones válidas del mismo lugar (seguros.py, signos), solo para comprobar: Luna nunca las ve."""
    validas = [x for x in _lista(crudo.get("alternativas")) if isinstance(x, str)][:MAX_ALTERNATIVAS]
    return {"alternativas": validas} if validas else {}


def _trabajo(crudo) -> dict | None:
    if not isinstance(crudo, dict) or crudo.get("clase") not in CLASES or not _texto(crudo.get("id")):
        return None
    puntos = [p for p in map(_punto, _lista(crudo.get("puntos"))) if p]
    return {"id": crudo["id"], "clase": crudo["clase"], "texto": _texto(crudo.get("texto")),
            "pregunta": _texto(crudo.get("pregunta")), "tema": _texto(crudo.get("tema")), "puntos": puntos,
            "dudosos": max(0, _entero(crudo.get("dudosos"))), "reto_id": _texto(crudo.get("reto_id")),
            **({"archivo": _texto(crudo.get("archivo"))[:MAX_ARCHIVO]} if _texto(crudo.get("archivo")) else {})}


def _ultimos(valores: list, clave) -> list:
    """Sin repetidos: si dos tienen la misma clave, queda el último, en su lugar."""
    vistos, quedan = set(), []
    for valor in reversed(valores):
        if clave(valor) not in vistos:
            vistos.add(clave(valor))
            quedan.append(valor)
    return quedan[::-1]


def _pausa(crudo) -> list:
    return _ultimos([t for t in map(_trabajo, _lista(crudo)) if t], lambda t: t["id"])[-MAX_PAUSA:]


def _explicado(crudo) -> dict | None:
    if not isinstance(crudo, dict) or not _texto(crudo.get("duda")):
        return None
    return {"duda": crudo["duda"], "paginas": [p for p in _lista(crudo.get("paginas")) if _entero(p, None) is not None]}


def _explicados(crudo) -> list:
    return [e for e in map(_explicado, _lista(crudo)) if e][-MAX_EXPLICADO:]


def _retos(crudo) -> list:
    return _ultimos([r for r in _lista(crudo) if _texto(r)], str)[-MAX_RETOS:]


def _antes(crudo, hondo: int = 1) -> dict | None:
    """Un paso atrás con forma válida, o None: un `antes` que no se entiende no puede vaciar la mesa al deshacer.

    Es la mesa del inicio de un turno, con su propio `antes` de un solo nivel (para regenerar ese turno y que deshacer
    siga sirviendo). Lo vacío no se guarda. `deshecho`: ese turno fue un deshacer, y no se deshace."""
    if not isinstance(crudo, dict) or not {"abierto", "pausa"} <= set(crudo) or not isinstance(crudo["pausa"], list):
        return None
    abierto = _trabajo(crudo["abierto"])
    if abierto is None and crudo["abierto"] is not None:
        return None
    paso = {"abierto": abierto, "pausa": _pausa(crudo["pausa"]), "explicado": _explicados(crudo.get("explicado")),
            "retos_vistos": _retos(crudo.get("retos_vistos")),
            "antes": _antes(crudo.get("antes"), hondo - 1) if hondo > 0 else None,
            "deshecho": crudo.get("deshecho") is True}
    return {k: v for k, v in paso.items() if k in ("abierto", "pausa") or v}


def abrir(crudo) -> dict:
    """La mesa guardada, limpia y recortada. Si falta, es de otra versión o está rota, una vacía. Nunca falla."""
    try:
        if not isinstance(crudo, dict) or _entero(crudo.get("version"), None) != VERSION:
            return vacia()
        return {"version": VERSION, "abierto": _trabajo(crudo.get("abierto")), "pausa": _pausa(crudo.get("pausa")),
                "antes": _antes(crudo.get("antes")), "explicado": _explicados(crudo.get("explicado")),
                "retos_vistos": _retos(crudo.get("retos_vistos"))}
    except Exception:  # una mesa rara (recursiva, enorme) no le quita la respuesta al alumno
        return vacia()


def guardar(mesa) -> dict:
    """Lo que vuelve a la página. `abrir` ya arma todo de nuevo: no comparte nada con la mesa en uso."""
    return abrir(mesa)


# --- Trabajos ---------------------------------------------------------------------------------------------------

def recordar_antes(mesa) -> dict:
    """Guarda la mesa como está (con su `antes` de un nivel), para poder deshacer un paso o regenerar el turno."""
    nueva = guardar(mesa)
    nueva["antes"] = _antes(nueva)
    return nueva


def _sin(trabajos: list, id_: str) -> list:
    return [t for t in trabajos if t["id"] != id_]


def _a_pausa(mesa: dict) -> dict:
    if mesa["abierto"] is not None:
        mesa["pausa"] = (_sin(mesa["pausa"], mesa["abierto"]["id"]) + [mesa["abierto"]])[-MAX_PAUSA:]
        mesa["abierto"] = None
    return mesa


def abrir_trabajo(mesa, trabajo: dict) -> dict:
    """Abre un trabajo nuevo; el que estaba abierto va a la pausa. Si el trabajo no trae id, se le pone uno."""
    if isinstance(trabajo, dict) and not _texto(trabajo.get("id")):
        trabajo = {**trabajo, "id": uuid.uuid4().hex[:8]}
    nuevo = _trabajo(trabajo)
    if nuevo is None:
        raise ValueError("trabajo sin clase válida")
    mesa = _a_pausa(recordar_antes(mesa))
    mesa["pausa"], mesa["abierto"] = _sin(mesa["pausa"], nuevo["id"]), nuevo
    return mesa


def reemplazar(mesa, trabajo: dict) -> dict:
    """La versión nueva de un trabajo (mismo id) toma su lugar y queda abierta: no pasa a la pausa. Si el abierto era
    otro, ese sí va a la pausa (tarea 16)."""
    nuevo = _trabajo(trabajo)
    if nuevo is None:
        raise ValueError("trabajo sin clase válida")
    actual = guardar(mesa)
    if actual["abierto"] is None or actual["abierto"]["id"] != nuevo["id"]:
        actual = _a_pausa(recordar_antes(actual))
    actual["pausa"], actual["abierto"] = _sin(actual["pausa"], nuevo["id"]), nuevo
    return actual


def pausar(mesa) -> dict:
    """Deja el trabajo abierto en la pausa. Sin trabajo abierto, la mesa queda igual."""
    actual = guardar(mesa)
    return actual if actual["abierto"] is None else _a_pausa(recordar_antes(actual))


def retomar(mesa, id_: str | None = None) -> dict:
    """Vuelve a abrir un trabajo en pausa (el de `id_` o el más reciente); el abierto pasa a la pausa."""
    actual = guardar(mesa)
    ids = [t["id"] for t in actual["pausa"]]
    if not ids or (id_ is not None and id_ not in ids):
        return actual
    lugar = ids.index(id_) if id_ is not None else len(ids) - 1
    mesa = recordar_antes(actual)
    elegido = mesa["pausa"].pop(lugar)
    mesa = _a_pausa(mesa)
    mesa["abierto"] = elegido
    return mesa


def deshacer(mesa) -> dict:
    """Vuelve un solo paso atrás. Un segundo deshacer seguido no hace nada."""
    nueva = guardar(mesa)
    if nueva["antes"] is not None:
        nueva["abierto"], nueva["pausa"], nueva["antes"] = nueva["antes"]["abierto"], nueva["antes"]["pausa"], None
    return nueva


SUYOS = ("texto", "analisis")   # trabajos con un texto del alumno: deshacer no los borra


def deshacible(antes) -> bool:
    """Hay un paso atrás y el turno que siguió no fue ya un deshacer."""
    atras = _antes(antes)
    return atras is not None and not atras.get("deshecho")


def volver(mesa, antes) -> dict:
    """El trabajo abierto y la pausa vuelven a `antes`. Un texto del alumno que no estaba en `antes` no se borra: queda
    en la pausa. Lo explicado y los retos vistos no se tocan. Si no es `deshacible`, la mesa queda igual."""
    actual, atras = guardar(mesa), _antes(antes)
    if not deshacible(atras):
        return actual
    estaban = {t["id"] for t in ([atras["abierto"]] if atras["abierto"] else []) + atras["pausa"]}
    nuevos = [t for t in actual["pausa"] + ([actual["abierto"]] if actual["abierto"] else [])
              if t["id"] not in estaban and t["clase"] in SUYOS]
    actual["abierto"], actual["pausa"] = atras["abierto"], _pausa(atras["pausa"] + nuevos)
    return guardar(actual)


def punto_actual(mesa) -> dict | None:
    """El primer punto todavía abierto (pendiente o encontrado) del trabajo abierto, o None."""
    abierto = guardar(mesa)["abierto"]
    if abierto is None:
        return None
    return next((p for p in abierto["puntos"] if p["estado"] in ABIERTOS), None)


# --- Lo que ve Luna ---------------------------------------------------------------------------------------------

def _oracion(texto: str, inicio: int, fin: int) -> str:
    """La oración del texto que contiene el punto; el texto entero si el lugar no calza."""
    if not (0 <= inicio <= fin <= len(texto)):
        return texto.strip()
    cortes = ".!?\n"
    desde = max(texto.rfind(c, 0, inicio) for c in cortes) + 1
    hasta = min((i for i in (texto.find(c, max(fin, inicio)) for c in cortes) if i >= 0), default=len(texto) - 1)
    return texto[desde:hasta + 1].strip()


def _vista_puntos(trabajo: dict) -> list[str]:
    lineas = []
    actual = next((p for p in trabajo["puntos"] if p["estado"] in ABIERTOS), None)
    for p in (p for p in trabajo["puntos"] if p["estado"] not in ABIERTOS):
        # Con un punto abierto no se da ningún subtipo: uno ya resuelto del mismo tema lo delataría.
        tema = f", {p['tema']}" if actual is None and p["tema"] else ""
        lineas.append(f"- Punto {p['n']} ({p['tipo']}{tema}): {p['estado']}.")
    abiertos = [p for p in trabajo["puntos"] if p["estado"] in ABIERTOS]
    if abiertos:
        # 29/12: sin saber cuántos había, Luna inventaba otros errores al conversar. Solo cuántos y de qué tipo.
        tipos = {}
        for p in abiertos:
            tipos[p["tipo"]] = tipos.get(p["tipo"], 0) + 1
        detalle = ", ".join(f"{n} de {t}" for t, n in tipos.items())
        lineas.append(f"Quedan {len(abiertos)} errores confirmados por resolver ({detalle}). Son los únicos errores "
                      "confirmados del texto: no señales otros.")
    if actual is not None:
        oracion = _oracion(trabajo["texto"], actual["inicio"], actual["fin"])
        lineas.append(f"Punto actual {actual['n']}: tipo {actual['tipo']}, {actual['estado']}; oración: «{oracion}»; "
                      f"ayudas dadas: {actual['ayudas']}, fallos: {actual['fallos']}.")
    return lineas


def _vista_abierto(trabajo: dict) -> list[str]:
    lineas = [f"Trabajo abierto ({trabajo['clase']}):", f"Texto: «{trabajo['texto']}»"]
    if trabajo["pregunta"]:
        lineas.append(f"Pregunta: «{trabajo['pregunta']}»")
    return lineas + _vista_puntos(trabajo)


def _vista_pausa(trabajo: dict) -> str:
    quedan = sum(p["estado"] in ABIERTOS for p in trabajo["puntos"])
    return f"- {trabajo['clase']} «{trabajo['texto']}» ({quedan} puntos sin terminar)."


def vista(mesa) -> str:
    """Lo que lee Luna. Nunca la corrección, el porqué ni el subtipo de un punto que sigue abierto."""
    m = guardar(mesa)
    lineas = _vista_abierto(m["abierto"]) if m["abierto"] else ["No hay trabajo abierto."]
    if m["pausa"]:
        lineas += ["Trabajos en pausa:"] + [_vista_pausa(t) for t in m["pausa"]]
    if m["explicado"]:
        lineas += ["Ya se explicó: " + "; ".join(e["duda"] for e in m["explicado"]) + "."]
    return "\n".join(lineas)
