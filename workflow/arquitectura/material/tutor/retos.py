"""Ejercicios del banco aprobado (tarea 19). Contrato en PLAN/2-CONTRATOS.md (`dar_ejercicio`, Trabajo `reto`).

Solo se dan ejercicios del banco (`quiz_practico.banco_aprobado`), nunca inventados, y se muestran con lo público de
`ejercicios.publico`. Sirven los que se responden en el chat: formatos escritos o de elección, de uno a cuatro campos,
sin imagen. No se repite uno de `retos_vistos`. Sin tema pedido se eligen temas ya vistos en clase a la fecha del
turno; un tema que no se reconoce no da ninguno. Dentro de un tema, primero los ejercicios que usan solo lo visto.
`falta_mostrar` dice qué parte del enunciado dado no está en la respuesta de Luna, para mostrarlo completo.

La clave no va en la mesa: el trabajo guarda `reto_id` y el enunciado que se mostró. `con_claves` arma una copia de
la mesa con la clave de cada reto, buscada por `reto_id`, para comprobar, dar la ayuda y mirar; `sin_claves` la saca
antes de guardar. `por_codigo` compara con la clave cuando no hay duda; lo demás lo lee la IA de comprobar.py.
"""
from __future__ import annotations

import json
import os
import random
import re
import sys
import unicodedata
from datetime import date

import calendario_curso
import ejercicios
from tutor import mesa as M

FORMATOS = ("texto", "normativa", "conjunciones", "eleccion")
MAX_CAMPOS = 4
_azar = random.Random()


def _banco_aprobado(tema: str) -> list[dict]:
    if os.environ.get("PLUMA_SIN_RED") == "1":   # las pruebas sin red ponen su propio banco
        return []
    import quiz_practico   # tarda en cargar: solo cuando hace falta el banco
    return quiz_practico.banco_tutor(tema)


banco = _banco_aprobado   # las pruebas lo reemplazan por un doble


def _del_banco(tema: str) -> list[dict]:
    """Los ejercicios aprobados del tema que se responden en el chat. Banco caído o tema vacío: []."""
    try:
        items = banco(tema) or []
    except Exception as exc:  # un banco caído o roto no tumba el turno: no hay ejercicio, pero queda anotado
        sys.stderr.write(f"tutor retos: el banco de «{tema}» no se pudo leer ({type(exc).__name__})\n")
        return []
    return [i for i in items if isinstance(i, dict) and _sirve(i)]


def _sirve(item: dict) -> bool:
    try:
        campos = ejercicios.campos(item)
    except (KeyError, TypeError):
        return False
    return (item.get("formato") in FORMATOS and 1 <= len(campos) <= MAX_CAMPOS and not item.get("imagen")
            and isinstance(item.get("id"), str) and bool(item.get("soluciones")))


def _temas(pedido: str, fecha: date) -> list[str]:
    """Los temas que nombra el pedido; un pedido vacío, los ya vistos en clase a esa fecha. Si nombra algo que no es
    un tema del banco, ninguno: nunca se da otro tema distinto del pedido."""
    if pedido.strip() in ejercicios.TEMAS:   # lo que elige Luna de la lista cerrada de dar_ejercicio
        return [pedido.strip()]
    if pedido.strip():
        return ejercicios.opciones_tema(pedido)
    vistos = {t for t, _ in calendario_curso.vistos(fecha)}
    return [t for t in ejercicios.TEMAS if t in vistos]


def elegir(pedido: str, fecha: date, dados: list[str]) -> dict | None:
    """Un ejercicio del banco que no esté en `dados`, o None. Primero los que usan solo lo visto en clase. Sin tema
    pedido, el tema sale al azar entre los vistos que tienen ejercicios sin usar."""
    vistos, con_ejercicios = calendario_curso.vistos(fecha), []
    for tema in _temas(pedido, fecha):
        quedan = [i for i in _del_banco(tema) if i["id"] not in dados]
        if quedan and pedido.strip():
            return _uno(quedan, vistos)
        con_ejercicios += [quedan] if quedan else []
    return _uno(_azar.choice(con_ejercicios), vistos) if con_ejercicios else None


def _uno(quedan: list[dict], vistos) -> dict:
    ya_vistos = [i for i in quedan if ejercicios.entra(i, vistos)]
    return _azar.choice(ya_vistos or quedan)


LETRAS = "abcdefghij"
_LETRA = re.compile(r"([a-j])\) (.+)")
_ELIGE = re.compile(r"(?:es\s+)?(?:la\s+)?(?:opci[oó]n\s+)?\(?([a-j])\)?[\s.!]*")


def mostrar(item: dict) -> dict:
    """{"enunciado", "opciones"}: lo público del ejercicio, tal cual; las opciones con su letra, en el orden del banco.

    La etiqueta de un campo puede traer la palabra o la oración a responder: va en el enunciado, salvo la de un único
    campo con opciones («Elige una»), que es solo formato."""
    visto = ejercicios.publico(item)
    partes = [visto["enunciado"]] + ([visto["texto"]] if visto["texto"] else [])
    campos = visto["campos"]
    if len(campos) > 1:
        partes += [f"- {c['etiqueta']}" + (f" ({' / '.join(c['opciones'])})" if c["opciones"] else "")
                   for c in campos]
    elif campos[0]["etiqueta"].strip() and not campos[0]["opciones"]:
        partes.append(f"- {campos[0]['etiqueta'].strip()}")
    opciones = list(campos[0]["opciones"]) if len(campos) == 1 else []
    return {"enunciado": "\n\n".join(partes), "opciones": [f"{LETRAS[k]}) {o}" for k, o in enumerate(opciones)]}


def completo(mostrado: dict) -> str:
    """El ejercicio como se muestra: el enunciado y, debajo, una opción por línea."""
    return "\n\n".join([mostrado["enunciado"], *(["\n".join(mostrado["opciones"])] if mostrado["opciones"] else [])])


def necesario(item: dict) -> list[str]:
    """Lo que el alumno necesita ver para responder: la consigna, el texto, cada opción y, si no hay texto, la etiqueta
    de cada campo que se escribe (ahí va la palabra). Las demás etiquetas son formato."""
    visto = ejercicios.publico(item)
    piezas = [visto["enunciado"]] + ([visto["texto"]] if visto["texto"] else [])
    for c in visto["campos"]:
        piezas += list(c["opciones"]) + ([c["etiqueta"]] if not c["opciones"] and not visto["texto"] else [])
    return [p for p in piezas if p.strip()]


def trabajo(item: dict, mostrado: dict) -> dict:
    """El trabajo `reto` para la mesa: el ejercicio como se mostró (con las letras) y `reto_id`, sin la clave."""
    texto = completo(mostrado)
    punto = {"n": 1, "tipo": "respuesta", "tema": item["tema"], "inicio": 0, "fin": len(texto), "fragmento": texto,
             "correccion": "", "cita": "", "pagina": None, "por_que": "", "estado": "pendiente", "ayudas": 0,
             "fallos": 0}
    return {"clase": "reto", "texto": texto, "tema": item["tema"], "reto_id": item["id"], "puntos": [punto]}


def opcion_elegida(trabajo_, respuesta):
    """«es la a», «la b», «opción c»: la opción de esa letra tal como se mostró; si no, la respuesta igual."""
    if not isinstance(trabajo_, dict) or trabajo_.get("clase") != "reto" or not isinstance(respuesta, str):
        return respuesta
    letra = _ELIGE.fullmatch(respuesta.strip().casefold())
    opciones = dict(m.groups() for m in map(_LETRA.fullmatch, trabajo_.get("texto", "").splitlines()) if m)
    return opciones.get(letra.group(1), respuesta) if letra else respuesta


# --- La clave, solo al comprobar ---------------------------------------------------------------------------------

def buscar(trabajo_: dict) -> dict | None:
    """El ejercicio del banco de un trabajo `reto`, por su `reto_id`; None si no se encuentra."""
    if not isinstance(trabajo_, dict) or trabajo_.get("clase") != "reto" or not trabajo_.get("reto_id"):
        return None
    return next((i for i in _del_banco(trabajo_.get("tema") or "") if i["id"] == trabajo_["reto_id"]), None)


def clave(item: dict) -> str:
    """La respuesta correcta como texto: el valor del campo, o «etiqueta: valor» de cada campo."""
    campos, primera = ejercicios.campos(item), item["soluciones"][0]
    if len(campos) == 1:
        return primera.get(campos[0]["id"], "")
    return "; ".join(f"{c['etiqueta']}: {primera.get(c['id'], '')}" for c in campos)


def _trabajos(m: dict) -> list[dict]:
    return ([m["abierto"]] if m["abierto"] else []) + m["pausa"]


def hay_reto(mesa) -> bool:
    return any(t["clase"] == "reto" for t in _trabajos(M.guardar(mesa)))


def con_claves(mesa) -> dict:
    """Una copia de la mesa con la clave de cada reto en su punto. Solo para usar en el turno: nunca se guarda."""
    m = M.guardar(mesa)
    for t in _trabajos(m):
        item = buscar(t)
        if item is not None:
            for p in t["puntos"]:
                p["correccion"], p["por_que"] = clave(item), item.get("explicacion") or ""
    return m


def _limpiar(trabajos: list) -> None:
    for t in trabajos:
        if isinstance(t, dict) and t.get("clase") == "reto":
            for p in t.get("puntos") or []:
                p["correccion"], p["por_que"] = "", ""


def sin_claves(mesa) -> dict:
    """La mesa sin la clave de ningún reto, también en sus pasos atrás."""
    m = M.guardar(mesa)
    paso = m
    while isinstance(paso, dict):
        _limpiar(([paso.get("abierto")] if paso.get("abierto") else []) + list(paso.get("pausa") or []))
        paso = paso.get("antes")
    return M.guardar(m)


def por_codigo(trabajo_: dict, respuesta: str) -> dict | None:
    """{n: "corrige" | "no"} si la clave lo dice sin duda; None si hace falta leerlo (o no hay clave)."""
    item, punto = buscar(trabajo_), next((p for p in trabajo_["puntos"] if p["estado"] in M.ABIERTOS), None)
    if item is None or punto is None or len(ejercicios.campos(item)) != 1:
        return None
    campo = ejercicios.campos(item)[0]
    try:
        if ejercicios.comparar(item, {campo["id"]: respuesta})["fraccion"] >= 1:
            return {punto["n"]: "corrige"}
    except Exception:  # una respuesta que el comparador no entiende la lee la IA
        return None
    literal = ejercicios.normalizar(respuesta)
    if campo["opciones"] and any(ejercicios.normalizar(o) == literal for o in campo["opciones"]):
        return {punto["n"]: "no"}   # eligió otra opción de la lista
    return None


_COMILLAS = str.maketrans("", "", "«»“”\"'‘’")


def _plano(texto: str) -> str:
    """Sin mayúsculas, comillas ni espacios de más: Luna puede citar el ejercicio entre comillas («Mi abuela materna
    recibirá una multa».) y sigue siendo el mismo texto (31/12). Los demás signos cuentan: en un ejercicio de comas
    son lo que se pregunta."""
    return " ".join(unicodedata.normalize("NFC", texto).casefold().translate(_COMILLAS).split())


def falta_mostrar(respuesta: str, dados: list[dict]) -> list[str]:
    """El ejercicio completo de cada uno dado en el turno al que le falta algo necesario en la respuesta de Luna.

    `dados`: [{"completo", "necesario"}]. Se compara sin mayúsculas, comillas ni espacios de más (_plano)."""
    plana = _plano(respuesta)
    return [d["completo"] for d in dados if any(_pieza(p) not in plana for p in d["necesario"])]


def _pieza(texto: str) -> str:
    """Una parte del ejercicio sin el signo final: Luna puede cerrar la consigna con dos puntos en vez de punto."""
    return _plano(texto).rstrip(".:;")


def tapar(valor, mesa):
    """`valor` con la clave y el porqué de cada reto de la mesa tapados, para anotarlo en la traza."""
    secretos = set()
    for t in _trabajos(M.guardar(mesa)):
        item = buscar(t)
        if item is not None:
            secretos |= {clave(item), item.get("explicacion") or ""}
            secretos |= {v for s in item["soluciones"] for v in s.values() if isinstance(v, str)}
    secretos = sorted((x for x in secretos if len(x.strip()) > 1), key=len, reverse=True)
    if not secretos:
        return valor
    texto = json.dumps(valor, ensure_ascii=False)
    for secreto in secretos:
        texto = texto.replace(json.dumps(secreto, ensure_ascii=False)[1:-1], "[clave]")
    return json.loads(texto)
