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

import os
import random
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
    return quiz_practico.banco_aprobado(tema)


banco = _banco_aprobado   # las pruebas lo reemplazan por un doble


def _del_banco(tema: str) -> list[dict]:
    """Los ejercicios aprobados del tema que se responden en el chat. Banco caído o tema vacío: []."""
    try:
        items = banco(tema) or []
    except Exception:  # un banco caído o roto no tumba el turno: no hay ejercicio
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
    if pedido.strip():
        return ejercicios.opciones_tema(pedido)
    vistos = {t for t, _ in calendario_curso.vistos(fecha)}
    return [t for t in ejercicios.TEMAS if t in vistos]


def elegir(pedido: str, fecha: date, dados: list[str]) -> dict | None:
    """Un ejercicio del banco que no esté en `dados`, o None. Primero los que usan solo lo visto en clase."""
    vistos = calendario_curso.vistos(fecha)
    for tema in _temas(pedido, fecha):
        quedan = [i for i in _del_banco(tema) if i["id"] not in dados]
        if quedan:
            ya_vistos = [i for i in quedan if ejercicios.entra(i, vistos)]
            return _azar.choice(ya_vistos or quedan)
    return None


def mostrar(item: dict) -> dict:
    """{"enunciado", "opciones"}: lo público del ejercicio, tal cual. Varios campos van nombrados en el enunciado."""
    visto = ejercicios.publico(item)
    partes = [visto["enunciado"]] + ([visto["texto"]] if visto["texto"] else [])
    campos = visto["campos"]   # la etiqueta de un campo puede traer la palabra o la oración a responder
    if len(campos) > 1:
        partes += [f"- {c['etiqueta']}" + (f" ({' / '.join(c['opciones'])})" if c["opciones"] else "")
                   for c in campos]
    elif campos[0]["etiqueta"].strip():
        partes.append(f"- {campos[0]['etiqueta'].strip()}")
    return {"enunciado": "\n\n".join(partes), "opciones": list(campos[0]["opciones"]) if len(campos) == 1 else []}


def trabajo(item: dict, mostrado: dict) -> dict:
    """El trabajo `reto` para la mesa: el enunciado mostrado y `reto_id`, sin la clave."""
    texto = mostrado["enunciado"] + ("\n\nOpciones: " + " / ".join(mostrado["opciones"]) if mostrado["opciones"]
                                     else "")
    punto = {"n": 1, "tipo": "respuesta", "tema": item["tema"], "inicio": 0, "fin": len(texto), "fragmento": texto,
             "correccion": "", "cita": "", "pagina": None, "por_que": "", "estado": "pendiente", "ayudas": 0,
             "fallos": 0}
    return {"clase": "reto", "texto": texto, "tema": item["tema"], "reto_id": item["id"], "puntos": [punto]}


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


def _plano(texto: str) -> str:
    return " ".join(texto.split())


def falta_mostrar(respuesta: str, enunciados: list[str]) -> list[str]:
    """Los enunciados dados en el turno que no están completos, tal cual, en la respuesta de Luna."""
    return [e for e in enunciados if _plano(e) not in _plano(respuesta)]
