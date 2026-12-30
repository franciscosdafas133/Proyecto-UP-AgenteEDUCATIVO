"""Analizar en vez de corregir: la respuesta comprobada de una pregunta sobre una oración (PLAN, tarea 18).

1. La teoría. La pregunta se busca en el manual como una duda (`manual.buscar`); el tema de la página más parecida es
   el tema del análisis y se usa su teoría completa (`manual.teoria_de`), no solo las páginas que llegaron: la regla
   puede estar en una página que la búsqueda dejó fuera. Si el manual no lo trata, no hay análisis. Un tema que aún no
   se vio ese día (`calendario_curso.corregibles`, como al revisar) tampoco se analiza.
   Riesgo: si la página más parecida es de otro tema (la pregunta nombra poco el tema, o dos temas comparten palabras),
   se resuelve con la teoría equivocada: lo más probable es que la teoría no alcance o que las dos no coincidan, pero
   podrían coincidir en una respuesta de otro tema. El tema elegido queda en el trabajo y en la traza.
2. Dos resoluciones a la vez, con razonamiento alto (uso «revisar») y solo esa teoría, con prompts/analizar.txt. Si
   las dos responden lo mismo (sin mayúsculas, tildes, comillas ni signos), esa es la respuesta del punto. Si no
   coinciden, o una falla, el punto queda sin respuesta: nadie puede decir que el alumno acierta. Si las dos dicen que
   la teoría no alcanza, es como si el manual no lo tratara.
3. La respuesta va en `correccion` de un único punto de tipo `respuesta`: la escalera y la mirada son las mismas. El
   lugar del punto es la oración entera: el lugar de un análisis es su respuesta, y la ayuda 3 no puede darla.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import calendario_curso
import citas
import temas_manual
from tutor import manual, modelo

INSTRUCCIONES = (Path(__file__).resolve().parent / "prompts" / "analizar.txt").read_text(encoding="utf-8")
LECTURAS = 2
PLAZO_S = 30.0
MAX_SALIDA = 8000    # el razonamiento cuenta dentro de la salida
FALLOS = (modelo.SinTiempo, modelo.Limite, modelo.Caida)
_TEXTO = {"type": "string"}
ESQUEMA = {"type": "object", "additionalProperties": False,
           "required": ["responde", "respuesta", "pagina", "cita", "por_que"],
           "properties": {"responde": {"type": "boolean"}, "respuesta": _TEXTO,
                          "pagina": {"type": ["integer", "null"]}, "cita": _TEXTO, "por_que": _TEXTO}}


def teoria(pregunta: str) -> tuple[str, list[dict]] | None:
    """(tema, páginas de teoría del tema) de lo que pregunta, o None si el manual no lo trata. IndiceCaido sube."""
    hallado = manual.buscar(pregunta)
    if not hallado.get("encontrado") or not hallado.get("paginas"):
        return None
    tema = temas_manual.paginas().get(hallado["paginas"][0]["pagina"], {}).get("tema")
    if not tema:
        return None
    try:
        paginas = manual.teoria_de([tema])
    except manual.TemaDesconocido:
        return None
    return (tema, paginas) if paginas else None


def _pedido(oracion: str, pregunta: str, paginas: list[dict]) -> list[dict]:
    """La teoría primero (se repite entre las dos resoluciones: caché) y lo del alumno al final."""
    de_teoria = "TEORÍA\n\n" + "\n\n".join(f'<pagina numero="{p["pagina"]}" titulo="{p["titulo"]}">\n{p["texto"]}\n'
                                           f'</pagina>' for p in paginas)
    return [modelo.usuario(de_teoria), modelo.usuario(f"ORACIÓN:\n{oracion}\n\nPREGUNTA:\n{pregunta}")]


def _resolver(pedido: list[dict]) -> dict | None:
    """Una resolución: {responde, respuesta, pagina, cita, por_que}, o None si falló o no trae lo pedido."""
    try:
        leido = modelo.objeto(INSTRUCCIONES, pedido, "analizar", ESQUEMA, uso="revisar", plazo=PLAZO_S,
                              max_salida=MAX_SALIDA)
    except FALLOS:
        return None
    if not isinstance(leido, dict) or not isinstance(leido.get("responde"), bool) or \
            not all(isinstance(leido.get(c), str) for c in ("respuesta", "cita", "por_que")):
        return None
    if leido["responde"] and not citas.plano(leido["respuesta"]):
        return None
    return leido


def _respaldo(lecturas: list[dict], paginas: list[dict]) -> tuple[str, int | None]:
    """(cita, página) de la primera lectura cuya cita está en la página que nombra; si ninguna, la del tema."""
    por_numero = {p["pagina"]: p for p in paginas}
    for leido in lecturas:
        pagina = por_numero.get(leido.get("pagina"))
        cita = citas.plano(leido["cita"])
        if pagina and cita and f" {cita} " in f" {citas.plano(pagina['texto'])} ":
            return leido["cita"].strip(), pagina["pagina"]
    return "", paginas[0]["pagina"]


def _punto(oracion: str, tema: str, respuesta: str, cita: str, pagina, por_que: str) -> dict:
    return {"n": 1, "tipo": "respuesta", "tema": tema, "inicio": 0, "fin": len(oracion), "fragmento": oracion,
            "correccion": respuesta, "cita": cita, "pagina": pagina, "por_que": por_que, "estado": "pendiente",
            "ayudas": 0, "fallos": 0}


def resolver_analisis(oracion: str, pregunta: str, fecha: date, hallada: tuple | None = None) -> dict:
    """{"tema", "punto", "coinciden"}; {"encontrado": False} si el manual no lo trata o su teoría no alcanza;
    {"tema_no_visto": True} si el tema aún no se vio; {"no_se_pudo": True} si fallaron las dos resoluciones.
    `hallada`: la (tema, páginas) de `teoria(pregunta)` si quien llama ya la buscó."""
    hallada = hallada or teoria(pregunta)
    if hallada is None:
        return {"encontrado": False}
    tema, paginas = hallada
    if tema not in {t for t, _ in calendario_curso.corregibles(fecha)}:
        return {"tema_no_visto": True}
    pedido = _pedido(oracion, pregunta, paginas)
    with ThreadPoolExecutor(max_workers=LECTURAS) as hilos:
        lecturas = list(hilos.map(lambda _: _resolver(pedido), range(LECTURAS)))
    if all(leido is None for leido in lecturas):
        return {"no_se_pudo": True}
    if all(leido is not None and not leido["responde"] for leido in lecturas):
        return {"encontrado": False}
    buenas = [leido for leido in lecturas if leido is not None and leido["responde"]]
    cita, pagina = _respaldo(buenas, paginas)
    coinciden = len(buenas) == LECTURAS and len({citas.plano(b["respuesta"]) for b in buenas}) == 1
    if not coinciden:
        return {"tema": tema, "coinciden": False, "punto": _punto(oracion, tema, "", cita, pagina, "")}
    respuesta = buenas[0]["respuesta"].strip().strip("«»\"“”'‘’").strip()
    return {"tema": tema, "coinciden": True,
            "punto": _punto(oracion, tema, respuesta, cita, pagina, buenas[0]["por_que"].strip())}
