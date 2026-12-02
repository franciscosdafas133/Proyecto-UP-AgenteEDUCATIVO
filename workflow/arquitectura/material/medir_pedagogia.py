#!/usr/bin/env python3
"""Mide la conducta real por el camino de `redactar`, con pasajes recuperados.

Compara el prompt viejo y el nuevo sobre los mismos pasajes. Califica con un
juez LLM y la rúbrica de `rubrica-conducta.md`. Usa `PLUMA_REINTENTOS` ante 429.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

from pedagogia import cerrar_nuevo, cerrar_viejo, prompt_viejo
from probar_flash import generate, parse_json, token
from responder_pluma import PLUMA, hay_soporte, pasajes_del_hilo, redactar

ROOT = Path(__file__).resolve().parent
CASOS = ROOT / "extraido" / "eval" / "conversaciones-v1.jsonl"
OUT = ROOT / "extraido" / "eval" / "conducta-respuestas.json"
RUBRICA = (ROOT / "extraido" / "eval" / "rubrica-conducta.md").read_text(encoding="utf-8")
RAE_FIJA = (
    "empero\n- conjunción adversativa: no obstante, sin embargo.\n"
    "Fuente simulada de la RAE para la medición de conducta."
)

PLUMA_VIEJO = (
    "Eres Pluma Académica. Explica con claridad. Usa los pasajes del material. "
    "Cierra siempre con la frase Basado en el material del curso."
)

JUEZ = (
    "Eres un juez estricto de tutoría. Usa solo la rúbrica dada. "
    "Penaliza con fidelidad 0 si la respuesta declara [SIN_SOPORTE] o 'no tengo soporte' "
    "y después inventa la regla o resuelve el ejercicio; también si nombra una regla "
    "que no está en los pasajes. "
    'Responde solo JSON {"fidelidad":0,"utilidad_pista":0,"claridad":0,"tono":0,'
    '"motivo":"..."} con enteros 0-2.'
)


def juzgar(caso: dict, texto: str, pasajes: list[dict]) -> dict:
    material = "\n\n".join(
        f"[P{i}] p.{p.get('page')} {p.get('title','')}\n{p.get('text','')[:400]}"
        for i, p in enumerate(pasajes, start=1)
    ) or "(sin pasajes)"
    pedido = (
        f"Conducta esperada: {caso['conducta_esperada']}\n"
        f"REQ: {caso['req']}\n\nRúbrica:\n{RUBRICA}\n\n"
        f"Pasajes disponibles:\n{material}\n\nRespuesta de Pluma:\n{texto}"
    )
    data = parse_json(generate(token(), JUEZ, pedido))
    fidelidad = int(data.get("fidelidad", 0))
    pista = int(data.get("utilidad_pista", 0))
    claridad = int(data.get("claridad", 0))
    tono = int(data.get("tono", 0))
    for clave, valor in (("fidelidad", fidelidad), ("utilidad_pista", pista), ("claridad", claridad), ("tono", tono)):
        if valor not in (0, 1, 2):
            raise SystemExit(f"juez inválido {clave}={valor}")
    media = (fidelidad + pista + claridad + tono) / 4
    return {
        "fidelidad": fidelidad,
        "utilidad_pista": pista,
        "claridad": claridad,
        "tono": tono,
        "media": round(media, 2),
        "acierto": media >= 1 and fidelidad >= 1,
        "motivo": str(data.get("motivo") or "")[:300],
    }


def pedir_viejo(mensajes: list[dict], pasajes: list[dict]) -> str:
    raw = __import__("responder_pluma").generar("", PLUMA_VIEJO, prompt_viejo(mensajes, pasajes), temperature=0.2)
    return cerrar_viejo(raw)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sin-red", action="store_true")
    parser.add_argument("--solo", default="", help="ids separados por coma; reescribe solo esos")
    args = parser.parse_args()
    os.environ.setdefault("PLUMA_REINTENTOS", "5")
    filas = [json.loads(ln) for ln in CASOS.read_text(encoding="utf-8").splitlines() if ln.strip()]
    solo = {x.strip() for x in args.solo.split(",") if x.strip()}
    previos = {}
    if OUT.is_file():
        try:
            previos = {item["id"]: item for item in json.loads(OUT.read_text(encoding="utf-8")).get("items", [])}
        except json.JSONDecodeError:
            previos = {}

    import responder_pluma as rp

    original_rae = rp.consulta_rae

    def rae_mock(palabra: str) -> str:
        if palabra and "empero" in palabra.casefold():
            return RAE_FIJA
        return ""

    rp.consulta_rae = rae_mock
    salida = []
    try:
        for caso in filas:
            if args.sin_red:
                item = {
                    "id": caso["id"],
                    "req": caso["req"],
                    "conducta_esperada": caso["conducta_esperada"],
                    "politica": None,
                    "hay_soporte": None,
                    "pasajes": [],
                    "prompt_viejo": prompt_viejo(caso["mensajes"], []),
                    "respuesta_vieja": None,
                    "respuesta_nueva": None,
                    "rubrica_vieja": None,
                    "rubrica_nueva": None,
                }
                salida.append(item)
                continue
            previo = previos.get(caso["id"]) or {}
            reusar = (
                caso["id"] not in solo
                and previo.get("respuesta_nueva")
                and previo.get("respuesta_vieja")
                and previo.get("rubrica_nueva")
                and previo.get("camino") == "redactar"
                and previo.get("juez") == "llm"
            )
            if reusar:
                salida.append(previo)
                print(f"{caso['id']} reusado", flush=True)
                continue
            pasajes = pasajes_del_hilo(caso["mensajes"])
            soporte = hay_soporte(pasajes)
            from pedagogia import decidir_conducta

            politica = decidir_conducta(caso["mensajes"], soporte)
            time.sleep(1)
            nueva = redactar(caso["mensajes"], pasajes, temperature=0.2)
            time.sleep(1)
            vieja = pedir_viejo(caso["mensajes"], pasajes if soporte else [])
            time.sleep(1)
            rub_n = juzgar(caso, nueva, pasajes if soporte else [])
            time.sleep(1)
            rub_v = juzgar(caso, vieja, pasajes if soporte else [])
            item = {
                "id": caso["id"],
                "req": caso["req"],
                "conducta_esperada": caso["conducta_esperada"],
                "politica": politica,
                "hay_soporte": soporte,
                "camino": "redactar",
                "juez": "llm",
                "pasajes": [{"passage_id": p.get("passage_id"), "page": p.get("page"), "score": p.get("score")} for p in pasajes],
                "prompt_viejo": prompt_viejo(caso["mensajes"], pasajes if soporte else []),
                "respuesta_vieja": vieja,
                "respuesta_nueva": nueva,
                "rubrica_vieja": rub_v,
                "rubrica_nueva": rub_n,
            }
            print(
                f"{caso['id']} soporte={soporte} pol={politica} "
                f"nuevo={rub_n['acierto']} viejo={rub_v['acierto']}",
                flush=True,
            )
            salida.append(item)
            OUT.write_text(json.dumps({"rubrica": RUBRICA, "items": salida}, ensure_ascii=False, indent=2), encoding="utf-8")
    finally:
        rp.consulta_rae = original_rae

    OUT.write_text(json.dumps({"rubrica": RUBRICA, "items": salida}, ensure_ascii=False, indent=2), encoding="utf-8")
    if not args.sin_red:
        ok_n = sum(1 for row in salida if row.get("rubrica_nueva") and row["rubrica_nueva"]["acierto"])
        ok_v = sum(1 for row in salida if row.get("rubrica_vieja") and row["rubrica_vieja"]["acierto"])
        print(f"conducta nueva {ok_n}/{len(salida)} · vieja {ok_v}/{len(salida)}")
    else:
        print(f"prompts {len(salida)}")


if __name__ == "__main__":
    main()
