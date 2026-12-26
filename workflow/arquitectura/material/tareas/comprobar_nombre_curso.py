#!/usr/bin/env python3
"""Comprueba que la página y el tutor llaman al curso «Propedéutico en Lenguaje», sin red."""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

os.environ["PLUMA_SIN_RED"] = "1"
ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parents[2]
sys.path.insert(0, str(ROOT))

import agente  # noqa: E402
import detector  # noqa: E402
import ejercicios  # noqa: E402
import entender  # noqa: E402
import juez  # noqa: E402
import responder_pluma as RP  # noqa: E402

NOMBRE = "Propedéutico en Lenguaje"
VIEJO = re.compile(r"nivelaci[oó]n\s+en\s+lenguaje", re.I)
# etiquetar.py pertenece a otra ficha (clasificar-openai) y ningún alumno lee ese texto.
OMITIR_TUTOR = {"etiquetar.py"}
OMITIR_TAREAS = {Path(__file__).name}


def _norm(texto: str) -> str:
    return " ".join(texto.split())


def _paginas_manual() -> dict[int, str]:
    ruta = ROOT / "extraido" / "2027-0" / "corpus-grafo.jsonl"
    return {
        fila["page"]: _norm(fila["text"])
        for ln in ruta.read_text(encoding="utf-8").splitlines()
        if ln.strip()
        for fila in [json.loads(ln)]
    }


def probar_pagina() -> None:
    chat = REPO / "chat-ia"
    curso = json.loads((chat / "lib" / "curso.json").read_text(encoding="utf-8"))
    assert curso["nombre"] == NOMBRE, curso["nombre"]
    assert curso["id"] == "nivelacion-lenguaje", curso["id"]
    assert curso["material"] == "material-nivelacion-2027-0", curso["material"]

    for rel in ("app/layout.tsx", "components/Chat.tsx", "components/Inicio.tsx"):
        texto = (chat / rel).read_text(encoding="utf-8")
        assert NOMBRE in texto, f"falta «{NOMBRE}» en {rel}"

    hallados: list[str] = []
    for carpeta in ("app", "components", "lib"):
        for ruta in sorted((chat / carpeta).rglob("*")):
            if not ruta.is_file() or ruta.suffix not in {".ts", ".tsx", ".json"}:
                continue
            if ".test." in ruta.name:
                continue
            if VIEJO.search(ruta.read_text(encoding="utf-8")):
                hallados.append(str(ruta.relative_to(REPO)))
    assert not hallados, f"nombre viejo en la página: {hallados}"


def probar_tutor() -> None:
    textos_activos = {
        "agente.AGENTE": agente.AGENTE,
        "agente.REVISOR": agente.REVISOR,
        "detector.FRASE_ATAQUE": detector.FRASE_ATAQUE,
        "ejercicios.REVISOR": ejercicios.REVISOR,
        "entender.sistema()": entender.sistema(),
        "juez.SISTEMA": juez.SISTEMA,
        "responder_pluma.PLUMA": RP.PLUMA,
        "responder_pluma.SOBRE_TI": RP.SOBRE_TI,
    }
    for nombre, texto in textos_activos.items():
        assert NOMBRE in texto, f"falta «{NOMBRE}» en {nombre}"
        assert not VIEJO.search(texto), f"nombre viejo en {nombre}"

    hallados: list[str] = []
    for ruta in sorted(ROOT.glob("*.py")):
        if ruta.name in OMITIR_TUTOR:
            continue
        if VIEJO.search(ruta.read_text(encoding="utf-8")):
            hallados.append(str(ruta.relative_to(REPO)))
    for ruta in sorted((ROOT / "tareas").glob("*.py")):
        if ruta.name in OMITIR_TAREAS:
            continue
        if VIEJO.search(ruta.read_text(encoding="utf-8")):
            hallados.append(str(ruta.relative_to(REPO)))
    assert not hallados, f"nombre viejo en el tutor: {hallados}"


def probar_practicas() -> None:
    manual = _paginas_manual()
    hallados: list[str] = []

    def revisar(valor, ruta: Path, clave: str = "", pagina: int | None = None) -> None:
        if isinstance(valor, dict):
            pag = valor.get("pagina") if isinstance(valor.get("pagina"), int) else pagina
            for k, v in valor.items():
                revisar(v, ruta, k, pag)
        elif isinstance(valor, list):
            for v in valor:
                revisar(v, ruta, clave, pagina)
        elif isinstance(valor, str) and VIEJO.search(valor):
            es_cita = (
                clave == "pasaje"
                and pagina in manual
                and _norm(valor.rstrip("…")) in manual[pagina]
            )
            if not es_cita:
                hallados.append(f"{ruta.relative_to(REPO)}:{clave}")

    for ruta in sorted((ROOT / "practicas" / "nivelacion-lenguaje").glob("*.json")):
        revisar(json.loads(ruta.read_text(encoding="utf-8")), ruta)
    assert not hallados, f"nombre viejo fuera de citas del manual: {hallados}"


def probar_reconocimiento_y_citas() -> None:
    for texto in (
        "Ese tema no está en el material de Propedéutico en Lenguaje.",
        "Ese tema no pertenece al Propedéutico en Lenguaje.",
        "Ese tema está fuera del Propedéutico en Lenguaje.",
        "Ese tema no está en el curso Propedéutico en Lenguaje.",
        # Textos ya guardados o con el nombre anterior siguen reconociéndose como rechazo.
        "Ese tema no está en el material de Nivelación en Lenguaje.",
        "Ese tema no pertenece a Nivelación en Lenguaje.",
        "Ese tema está fuera de Nivelación en Lenguaje.",
        "Ese tema no está en el curso Nivelación en Lenguaje.",
    ):
        assert RP.es_rechazo(texto), texto

    patron = RP._CITA_DE_APOYO.pattern
    assert r"[ \t]{0,3}" in patron and r"[ \t]*" not in patron, patron
    assert RP._CITA_DE_APOYO.sub(lambda m: m.group(0) if m.group(1) else "", "Mira la coma   (p. 27).") == "Mira la coma."
    assert RP._CITA_DE_APOYO.sub(lambda m: m.group(0) if m.group(1) else "", "En (p. 27) solo se nombra.") == "En (p. 27) solo se nombra."


def main() -> None:
    probar_pagina()
    probar_tutor()
    probar_practicas()
    probar_reconocimiento_y_citas()
    print("nombre del curso ok")


if __name__ == "__main__":
    main()
