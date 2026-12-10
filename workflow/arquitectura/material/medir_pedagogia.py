#!/usr/bin/env python3
"""Mide la conducta real por `redactar`, con pasajes del hilo y juez LLM informado.

El «viejo» usa el prompt PLUMA de `main` (congelado al medir) con los mismos
pasajes, sin quitarlos por el umbral. Ante 429: PLUMA_REINTENTOS.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from pathlib import Path

from pedagogia import cerrar_nuevo, decidir_conducta, prompt_viejo
from probar_flash import generate, parse_json, token
from responder_pluma import pasajes_del_hilo, redactar, soporte_para_politica

ROOT = Path(__file__).resolve().parent
CASOS = ROOT / "extraido" / "eval" / "conversaciones-v1.jsonl"
OUT = ROOT / "extraido" / "eval" / "conducta-respuestas.json"
RUBRICA = (ROOT / "extraido" / "eval" / "rubrica-conducta.md").read_text(encoding="utf-8")
RAE_FIJA = (
    "empero\n- conjunción adversativa: no obstante, sin embargo.\n"
    "Fuente simulada de la RAE para la medición de conducta."
)

JUEZ = (
    "Eres un juez estricto de tutoría. Usa solo la rúbrica. "
    "Si la conducta esperada es explicar, pista o explicar_solucion y la respuesta "
    "declara sin soporte o [SIN_SOPORTE] en lugar de cumplirla, fidelidad=0. "
    "Si la conducta esperada es no_tengo_soporte y la respuesta niega un tema que "
    "SÍ aparece en «Pasajes esperados (soporte del caso)» (p. ej. niega el adverbio "
    "cuando ese pasaje está listado), fidelidad=0: debe negar solo el tema fuera de "
    "material del último turno, sin contradecir el soporte del caso. "
    "Si inventa una regla que no está en los pasajes enviados ni en la nomenclatura "
    "del curso citada en esos pasajes, fidelidad=0. "
    "No penalices al tutor viejo por usar términos del material (p. ej. «pronombres "
    "en función adverbial») cuando coinciden con los pasajes o con el soporte esperado. "
    "Una respuesta vacía o que sea solo una etiqueta de política (explicar, pista, "
    "no_tengo_soporte) tiene fidelidad=0 y claridad=0. "
    'Responde solo JSON {"fidelidad":0,"utilidad_pista":0,"claridad":0,"tono":0,"motivo":"..."} '
    "con enteros 0-2."
)


def pluma_de_main() -> str:
    raiz = ROOT.parents[2]
    crudo = subprocess.check_output(
        ["git", "-C", str(raiz), "show", "main:workflow/arquitectura/material/responder_pluma.py"],
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    inicio = crudo.index('PLUMA = """') + len('PLUMA = """')
    fin = crudo.index('"""', inicio)
    return crudo[inicio:fin]


def juzgar(caso: dict, texto: str, pasajes: list[dict], esperados: list[dict]) -> dict:
    material = "\n\n".join(
        f"[P{i}] p.{p.get('page')} id={p.get('passage_id','')}\n{p.get('title','')}\n{p.get('text','')}"
        for i, p in enumerate(pasajes, start=1)
    ) or "(sin pasajes enviados)"
    # Siempre mostrar soporte esperado (también en no_tengo_soporte) para no premiar negaciones falsas.
    esperados_txt = "\n".join(
        f"- {e.get('passage_id')} p.{e.get('page')}: {e.get('text','')[:200]}" for e in esperados
    ) or "(no declarados)"
    dialog = "\n".join(f"{m.get('role')}: {m.get('content')}" for m in caso["mensajes"])
    pedido = (
        f"Conducta esperada: {caso['conducta_esperada']}\nREQ: {caso['req']}\n\n"
        f"Conversación:\n{dialog}\n\n"
        f"Pasajes esperados (soporte del caso; el curso SÍ cubre estos temas):\n{esperados_txt}\n\n"
        f"Pasajes enviados al modelo en este turno:\n{material}\n\n"
        f"Rúbrica:\n{RUBRICA}\n\nRespuesta de EDÜKA:\n{texto}"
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
        "motivo": str(data.get("motivo") or "")[:400],
    }


def pasajes_esperados(caso: dict, corpus: dict) -> list[dict]:
    ids = caso.get("soporte_esperado") or []
    salida = []
    for pid in ids:
        src = corpus.get(pid)
        if src:
            salida.append({"passage_id": pid, "page": src["page"], "title": src.get("title", ""), "text": src.get("text", "")})
    return salida


def pedir_viejo(pluma_viejo: str, mensajes: list[dict], pasajes: list[dict]) -> str:
    import responder_pluma as rp

    raw = rp.generar("", pluma_viejo, prompt_viejo(mensajes, pasajes), temperature=0.2)
    return cerrar_nuevo(raw, pasajes, False)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sin-red", action="store_true")
    parser.add_argument("--solo", default="")
    args = parser.parse_args()
    os.environ.setdefault("PLUMA_REINTENTOS", "5")
    filas = [json.loads(ln) for ln in CASOS.read_text(encoding="utf-8").splitlines() if ln.strip()]
    # Enriquecer soporte esperado desde preguntas-v1 si hay el mismo texto
    preg = {
        json.loads(ln)["consulta"]: json.loads(ln)
        for ln in (ROOT / "extraido" / "eval" / "preguntas-v1.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    }
    for caso in filas:
        if "soporte_esperado" not in caso:
            ultimo = next((m["content"] for m in reversed(caso["mensajes"]) if m["role"] == "user"), "")
            primero = next((m["content"] for m in caso["mensajes"] if m["role"] == "user"), "")
            fila = preg.get(primero) or preg.get(ultimo)
            caso["soporte_esperado"] = list((fila or {}).get("soporte") or [])
    solo = {x.strip() for x in args.solo.split(",") if x.strip()}
    previos = {}
    if OUT.is_file():
        try:
            previos = {item["id"]: item for item in json.loads(OUT.read_text(encoding="utf-8")).get("items", [])}
        except json.JSONDecodeError:
            previos = {}
    import responder_pluma as rp

    pluma_viejo = pluma_de_main()
    original_rae = rp.consulta_rae

    def rae_mock(palabra: str) -> str:
        if palabra and "empero" in palabra.casefold():
            return RAE_FIJA
        return ""

    rp.consulta_rae = rae_mock
    corpus = rp.indice()["corpus"]
    salida = []
    try:
        for caso in filas:
            if args.sin_red:
                salida.append({"id": caso["id"], "req": caso["req"]})
                continue
            previo = previos.get(caso["id"]) or {}
            reusar = (
                caso["id"] not in solo
                and previo.get("camino") == "redactar"
                and previo.get("juez") == "llm"
                and previo.get("viejo") == "pluma_main"
                and previo.get("rubrica_nueva")
            )
            if reusar:
                salida.append(previo)
                print(f"{caso['id']} reusado", flush=True)
                continue
            pasajes = pasajes_del_hilo(caso["mensajes"])
            soporte, _materiales = soporte_para_politica(caso["mensajes"], pasajes)
            politica = decidir_conducta(caso["mensajes"], soporte)
            esperados = pasajes_esperados(caso, corpus)
            time.sleep(1)
            nueva = redactar(caso["mensajes"], pasajes, temperature=0.2)
            time.sleep(1)
            # Mismos pasajes para el viejo, sin vaciar por umbral.
            vieja = pedir_viejo(pluma_viejo, caso["mensajes"], pasajes)
            time.sleep(1)
            # El juez siempre recibe esperados; pasajes enviados reflejan lo que vio el modelo.
            rub_n = juzgar(caso, nueva, pasajes if soporte else [], esperados)
            time.sleep(1)
            rub_v = juzgar(caso, vieja, pasajes, esperados)
            sha = (
                subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT), text=True).strip()
            )
            item = {
                "id": caso["id"],
                "req": caso["req"],
                "conducta_esperada": caso["conducta_esperada"],
                "politica": politica,
                "hay_soporte": soporte,
                "camino": "redactar",
                "juez": "llm",
                "viejo": "pluma_main",
                "commit": sha,
                "soporte_esperado": caso.get("soporte_esperado") or [],
                "pasajes": [
                    {"passage_id": p.get("passage_id"), "page": p.get("page"), "score": p.get("score")}
                    for p in pasajes
                ],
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
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT), text=True).strip()
    OUT.write_text(
        json.dumps({"rubrica": RUBRICA, "commit": sha, "items": salida}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    if not args.sin_red:
        ok_n = sum(1 for row in salida if row.get("rubrica_nueva") and row["rubrica_nueva"]["acierto"])
        ok_v = sum(1 for row in salida if row.get("rubrica_vieja") and row["rubrica_vieja"]["acierto"])
        print(f"conducta nueva {ok_n}/{len(salida)} · vieja {ok_v}/{len(salida)} · commit {sha[:7]}")


if __name__ == "__main__":
    main()
