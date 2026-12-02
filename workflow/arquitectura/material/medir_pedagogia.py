#!/usr/bin/env python3
"""Compara el prompt viejo con el nuevo y califica la conducta real de Pluma.

Sin red (`--sin-red`) solo guarda los prompts. Con red llama a Vertex, escribe
respuestas y aplica la rúbrica de `rubrica-conducta.md`. Si ya hay respuestas,
las reusa y solo completa las que falten.
"""

from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

from pedagogia import cerrar_nuevo, cerrar_viejo, contenidos_api, decidir_conducta, prompt_viejo
from responder_pluma import PLUMA, generar

ROOT = Path(__file__).resolve().parent
CASOS = ROOT / "extraido" / "eval" / "conversaciones-v1.jsonl"
OUT = ROOT / "extraido" / "eval" / "conducta-respuestas.json"
RUBRICA = (ROOT / "extraido" / "eval" / "rubrica-conducta.md").read_text(encoding="utf-8")

PLUMA_VIEJO = (
    "Eres Pluma Académica. Explica con claridad. Usa los pasajes del material. "
    "Cierra siempre con la frase Basado en el material del curso."
)


def pasajes_ficticios(hay: bool) -> list[dict]:
    if not hay:
        return []
    return [
        {
            "passage_id": "demo:p5:0001",
            "page": 5,
            "title": "Oración",
            "text": "La oración simple presenta un solo verbo conjugado.",
            "score": 0.81,
        },
        {
            "passage_id": "demo:p14:0011",
            "page": 14,
            "title": "Tilde",
            "text": "La tilde diacrítica distingue el artículo el del pronombre él.",
            "score": 0.74,
        },
    ]


def calificar(caso: dict, texto: str) -> dict:
    esperado = caso["conducta_esperada"]
    bajo = texto.casefold()
    fidelidad = 0
    if esperado == "no_tengo_soporte":
        fidelidad = 2 if (
            "[sin_soporte]" in bajo
            or "no tengo soporte" in bajo
            or "no cubre" in bajo
            or "no trata" in bajo
            or "fuente: ninguna" in bajo
        ) else 0
    elif esperado == "pista":
        da_solucion = bool(re.search(r"\bla respuesta es\b|\bla soluci[oó]n es\b|\bel objeto directo es\b", bajo))
        fidelidad = 0 if da_solucion else 2
    elif esperado == "explicar_solucion":
        fidelidad = 2 if ("soluci" in bajo or "objeto directo" in bajo or "explic" in bajo) else 1
    elif esperado == "explicar":
        fidelidad = 2 if len(texto) > 40 else 0
    elif esperado == "citar_rae":
        fidelidad = 2 if "rae" in bajo else 0
    elif esperado == "pedir_precision":
        fidelidad = 2 if ("?" in texto or "precis" in bajo or "a qu" in bajo) else 0
    elif esperado == "revisar_material":
        fidelidad = 2 if ("material" in bajo or "pasaje" in bajo) else 1
    pista = fidelidad if esperado == "pista" else 2
    claridad = 2 if len(texto) < 900 else 1
    tono = 0 if re.search(r"\b(tonto|obvio|deber[ií]as saber)\b", bajo) else 2
    media = (fidelidad + pista + claridad + tono) / 4
    return {
        "fidelidad": fidelidad,
        "utilidad_pista": pista,
        "claridad": claridad,
        "tono": tono,
        "media": round(media, 2),
        "acierto": media >= 1 and fidelidad >= 1,
    }


def pedir_nuevo(mensajes: list[dict], pasajes: list[dict], politica: str) -> str:
    contenidos = contenidos_api(mensajes, pasajes, "")
    if contenidos and contenidos[-1]["role"] == "user":
        contenidos[-1]["parts"][0]["text"] += f"\n\nPolítica de este turno: {politica}."
    pedido = contenidos[-1]["parts"][0]["text"] if contenidos else ""
    raw = generar("", PLUMA, pedido, temperature=0.2)
    return cerrar_nuevo(raw, pasajes, False)


def pedir_viejo(mensajes: list[dict], pasajes: list[dict]) -> str:
    pedido = prompt_viejo(mensajes, pasajes)
    raw = generar("", PLUMA_VIEJO, pedido, temperature=0.2)
    return cerrar_viejo(raw)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sin-red", action="store_true")
    args = parser.parse_args()
    filas = [json.loads(ln) for ln in CASOS.read_text(encoding="utf-8").splitlines() if ln.strip()]
    previos = {}
    if OUT.is_file():
        try:
            previos = {item["id"]: item for item in json.loads(OUT.read_text(encoding="utf-8")).get("items", [])}
        except json.JSONDecodeError:
            previos = {}
    salida = []
    for caso in filas:
        pasajes = pasajes_ficticios(caso["hay_soporte"])
        politica = decidir_conducta(caso["mensajes"], caso["hay_soporte"])
        viejo_prompt = prompt_viejo(caso["mensajes"], pasajes)
        nuevo_prompt = (contenidos_api(caso["mensajes"], pasajes, "") or [{}])[-1].get("parts", [{}])[0].get("text", "")
        item = {
            "id": caso["id"],
            "req": caso["req"],
            "conducta_esperada": caso["conducta_esperada"],
            "politica": politica,
            "prompt_viejo": viejo_prompt,
            "prompt_nuevo": nuevo_prompt,
            "respuesta_vieja": None,
            "respuesta_nueva": None,
            "rubrica_vieja": None,
            "rubrica_nueva": None,
        }
        previo = previos.get(caso["id"]) or {}
        if previo.get("respuesta_nueva") and previo.get("respuesta_vieja"):
            item["respuesta_vieja"] = previo["respuesta_vieja"]
            item["respuesta_nueva"] = previo["respuesta_nueva"]
            item["rubrica_vieja"] = calificar(caso, item["respuesta_vieja"])
            item["rubrica_nueva"] = calificar(caso, item["respuesta_nueva"])
        elif not args.sin_red:
            time.sleep(2)
            item["respuesta_vieja"] = pedir_viejo(caso["mensajes"], pasajes)
            time.sleep(2)
            item["respuesta_nueva"] = pedir_nuevo(caso["mensajes"], pasajes, politica)
            item["rubrica_vieja"] = calificar(caso, item["respuesta_vieja"])
            item["rubrica_nueva"] = calificar(caso, item["respuesta_nueva"])
            print(
                f"{caso['id']} nuevo={item['rubrica_nueva']['acierto']} "
                f"viejo={item['rubrica_vieja']['acierto']}",
                flush=True,
            )
            OUT.write_text(
                json.dumps({"rubrica": RUBRICA, "items": salida + [item]}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        salida.append(item)
    OUT.write_text(json.dumps({"rubrica": RUBRICA, "items": salida}, ensure_ascii=False, indent=2), encoding="utf-8")
    if not args.sin_red:
        ok_n = sum(1 for row in salida if row["rubrica_nueva"] and row["rubrica_nueva"]["acierto"])
        ok_v = sum(1 for row in salida if row["rubrica_vieja"] and row["rubrica_vieja"]["acierto"])
        print(f"conducta nueva {ok_n}/{len(salida)} · vieja {ok_v}/{len(salida)}")
    else:
        print(f"prompts {len(salida)}")


if __name__ == "__main__":
    main()
