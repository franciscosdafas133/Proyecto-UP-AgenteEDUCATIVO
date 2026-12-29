"""Leer un texto con el manual delante: una lectura con razonamiento alto propone errores (PLAN, tarea 08).

Va aparte de revisar.py para que ningún archivo pase de 300 líneas; usa su `oraciones`.

La lectura recibe siempre las mismas instrucciones (prompts/revisar.txt) y, en este orden, el MANUAL (las páginas de
teoría de los temas que se pueden corregir ese día) y el TEXTO numerado por oraciones y marcado con saneo: lo que cambia
con el texto va al final, para aprovechar la caché. El esquema solo admite los temas enviados. No se le dice cuántos
errores buscar. Lo propuesto no es seguro todavía: lo comprueba la tarea 09.
"""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import calendario_curso
import saneo
import temas_manual
from tutor import manual, modelo
from tutor.revisar import oraciones

INSTRUCCIONES = (Path(__file__).resolve().parent / "prompts" / "revisar.txt").read_text(encoding="utf-8")
TIPOS = ["tilde", "signo", "concordancia", "otro"]
CAMPOS = ["oracion", "fragmento", "correccion", "tipo", "tema", "pagina", "cita", "por_que"]
PLAZO_S = 60.0       # el razonamiento alto tarda más que una vuelta de Luna
MAX_SALIDA = 16000   # el razonamiento cuenta dentro de la salida
FALLOS = (modelo.SinTiempo, modelo.Limite, modelo.Caida, manual.IndiceCaido)


def _temas(fecha: date) -> list[str]:
    """Los temas de un fragmento que se pueden corregir ese día, en el orden del manual."""
    vistos = {tema for tema, _ in calendario_curso.corregibles(fecha)}
    return [t for t in temas_manual.temas_detectables() if t in vistos]


def _manual(fecha: date) -> tuple[list[str], str]:
    """(temas enviados, MANUAL). Un tema sin páginas de teoría no se envía."""
    enviados, partes = [], []
    for tema in _temas(fecha):
        paginas = manual.teoria_de([tema])
        if not paginas:
            continue
        enviados.append(tema)
        partes.append(f"## Tema: {tema}")
        partes += [f'<pagina numero="{p["pagina"]}" titulo="{p["titulo"]}">\n{p["texto"]}\n</pagina>' for p in paginas]
    return enviados, "MANUAL\n\n" + "\n\n".join(partes)


def _texto(partes: list[dict]) -> str:
    return "TEXTO\n\n" + saneo.marcar("\n".join(f"[{o['n']}] {o['texto']}" for o in partes))


def _esquema(temas: list[str]) -> dict:
    texto = {"type": "string"}
    error = {"type": "object", "additionalProperties": False, "required": list(CAMPOS), "properties": {
        "oracion": {"type": "integer"}, "fragmento": texto, "correccion": texto,
        "tipo": {"type": "string", "enum": list(TIPOS)}, "tema": {"type": "string", "enum": list(temas)},
        "pagina": {"type": ["integer", "null"]}, "cita": texto, "por_que": texto}}
    return {"type": "object", "additionalProperties": False, "required": ["errores"],
            "properties": {"errores": {"type": "array", "items": error}}}


def _valido(error, temas: list[str]) -> bool:
    if not isinstance(error, dict) or any(c not in error for c in CAMPOS):
        return False
    textos = all(isinstance(error[c], str) for c in ("fragmento", "correccion", "cita", "por_que"))
    pagina = error["pagina"] is None or (isinstance(error["pagina"], int) and not isinstance(error["pagina"], bool))
    return (textos and pagina and isinstance(error["oracion"], int) and error["tipo"] in TIPOS
            and error["tema"] in temas)


def _lugar(fragmento: str, oracion: dict | None) -> tuple[int | None, int | None, int]:
    """(inicio, fin) de la primera aparición tal cual en su oración, en el texto del alumno, y cuántas veces está.

    Solo cede en los espacios (uno o varios, o un salto de línea) y nunca corta una palabra."""
    piezas = fragmento.split()
    if oracion is None or not piezas:
        return None, None, 0
    patron = r"\s+".join(map(re.escape, piezas))
    patron = (r"(?<!\w)" if re.match(r"\w", piezas[0]) else "") + patron
    patron += r"(?!\w)" if re.search(r"\w$", piezas[-1]) else ""
    halladas = list(re.finditer(patron, oracion["texto"]))
    if not halladas:
        return None, None, 0
    return oracion["inicio"] + halladas[0].start(), oracion["inicio"] + halladas[0].end(), len(halladas)


def leer(texto: str, fecha: date) -> dict:
    """Errores propuestos, aún sin comprobar.

    {"errores": [{oracion, fragmento, correccion, tipo, tema, pagina, cita, por_que, inicio, fin, veces}],
    "temas": [enviados]}; {"sin_temas_vistos": True} si ese día no hay temas que corregir (no se llama a la IA);
    {"no_se_pudo": True, "motivo": str} si la IA o el manual fallan. `inicio` y `fin` son posiciones en `texto`, o
    None si el fragmento no está tal cual en su oración; `veces` dice cuántas veces está en ella.
    """
    if not _temas(fecha):
        return {"sin_temas_vistos": True}
    partes = oraciones(texto)
    try:
        temas, de_manual = _manual(fecha)
        if not temas:
            return {"sin_temas_vistos": True}
        respuesta = modelo.objeto(INSTRUCCIONES, [modelo.usuario(de_manual), modelo.usuario(_texto(partes))],
                                  "errores", _esquema(temas), uso="revisar", plazo=PLAZO_S, max_salida=MAX_SALIDA)
    except FALLOS as exc:
        return {"no_se_pudo": True, "motivo": f"{type(exc).__name__}: {exc}"[:300]}
    propuestos = respuesta.get("errores") if isinstance(respuesta, dict) else None
    if not isinstance(propuestos, list):
        return {"no_se_pudo": True, "motivo": "la respuesta no trae la lista de errores"}
    por_numero = {o["n"]: o for o in partes}
    errores = []
    for error in propuestos:
        if not _valido(error, temas):
            continue
        inicio, fin, veces = _lugar(error["fragmento"], por_numero.get(error["oracion"]))
        errores.append({**{c: error[c] for c in CAMPOS}, "inicio": inicio, "fin": fin, "veces": veces})
    return {"errores": errores, "temas": temas}
