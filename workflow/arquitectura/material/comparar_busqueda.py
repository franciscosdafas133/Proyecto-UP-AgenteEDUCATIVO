#!/usr/bin/env python3
"""Comparación 1: qué páginas le llegan a PLUMA en main (Gemini, historial guardado) y en el flujo nuevo.

Reutiliza las fichas de la última corrida de `medir_flujo.py busqueda` (no llama al LLM); solo embebe
las consultas (menos de 0,001 $). Mide, para las preguntas con página correcta marcada:
  - la página correcta le llega a PLUMA;
  - la teoría del tema le llega a PLUMA (si la pregunta es de un tema, no de una lectura);
  - en los ejercicios cuya oración está en el manual: le llega el ejercicio, y teoría + ejercicio juntos.

    python3 comparar_busqueda.py
"""
from __future__ import annotations

import glob
import json
import re
import unicodedata
from pathlib import Path

import flujo
import proveedor_openai as PO
import responder_pluma as RP
import temas_manual

ROOT = Path(__file__).resolve().parent
EVAL = ROOT / "extraido" / "eval"


def plano(texto: str) -> str:
    texto = "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^a-z0-9ñ ]", " ", texto).split())


def pagina(pid: str) -> int:
    return int(pid.split(":")[1][1:])


def main() -> None:
    tipos = temas_manual.paginas()
    textos = {json.loads(l)["page"]: plano(json.loads(l)["text"]) for l in (ROOT / "extraido" / "paginas.jsonl").open(encoding="utf-8")}
    corrida = sorted(glob.glob(str(EVAL / "flujo-nuevo" / "busqueda-2*.json")))[-1]
    filas = [f for f in json.load(open(corrida, encoding="utf-8"))["filas"] if f["grupo"] == "original" and f["oro"]]
    gemini = {f["id"]: f for f in json.load(open(EVAL / "corridas" / "dpr.json", encoding="utf-8"))["filas"] if f["soporte"]}

    def paginas_gemini(fila: dict) -> list[int]:
        salida = []
        for pid in fila["ranking_10"]:
            if pagina(pid) not in salida:
                salida.append(pagina(pid))
        return salida[:5]  # main le manda 5 páginas a PLUMA

    def paginas_nuevo(fila: dict) -> list[int]:
        RP.abrir_peticion()
        pasajes, _, _ = flujo.buscar_ancho(fila["ficha"], {})
        RP.cerrar_peticion()
        return [p["page"] for p in pasajes]

    def medir(fila: dict, enviadas: list[int]) -> dict:
        oro = {pagina(p) for p in fila["oro"]}
        temas = {tipos[p]["tema"] for p in oro if p in tipos and tipos[p]["tipo"] in ("teoria", "ejercicio")}
        teoria = any((tipos.get(p) or {}).get("tipo") == "teoria" and tipos[p]["tema"] in temas for p in enviadas) if temas else None
        frase = re.search(r":\s*(.+)$", fila["q"]) or re.search(r"«(.+?)»", fila["q"])
        frase = plano(frase.group(1))[:30] if frase else ""
        ejercicio_pag = [p for p, t in textos.items() if len(frase) >= 20 and frase in t and (tipos.get(p) or {}).get("tipo") == "ejercicio"]
        ejercicio = any(p in enviadas for p in ejercicio_pag) if ejercicio_pag else None
        return {"correcta": bool(oro & set(enviadas)), "teoria": teoria, "ejercicio": ejercicio,
                "par": (bool(teoria) and bool(ejercicio)) if ejercicio_pag else None}

    def resumen(nombre: str, medidas: list[dict]) -> None:
        def cuenta(clave):
            vals = [m[clave] for m in medidas if m[clave] is not None]
            return f"{sum(vals)}/{len(vals)}"
        print(f"{nombre:34} correcta {cuenta('correcta'):6} teoría del tema {cuenta('teoria'):6} "
              f"ejercicio {cuenta('ejercicio'):5} teoría+ejercicio {cuenta('par')}")

    nuevas = {f["id"]: paginas_nuevo(f) for f in filas}
    comunes = [f for f in filas if f["id"] in gemini]
    print(f"Preguntas comunes con el historial de Gemini: {len(comunes)}")
    resumen("Gemini (main, 5 páginas)", [medir(f, paginas_gemini(gemini[f["id"]])) for f in comunes])
    resumen("OpenAI flujo nuevo (8 páginas)", [medir(f, nuevas[f["id"]]) for f in comunes])
    print(f"\nLas {len(filas)} preguntas del banco:")
    resumen("OpenAI flujo nuevo (8 páginas)", [medir(f, nuevas[f["id"]]) for f in filas])
    gasto = sum(u["entrada"] for u in PO.USO) * 0.13 / 1e6
    print(f"\ngasto: {gasto:.5f} $ (solo embeddings) · fichas de {Path(corrida).name}")


if __name__ == "__main__":
    main()
