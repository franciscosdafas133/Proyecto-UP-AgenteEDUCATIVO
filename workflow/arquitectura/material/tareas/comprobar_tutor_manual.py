#!/usr/bin/env python3
"""Tarea 05 de la versión nueva (tutor): buscar en el manual, sin red.

El índice y los embeddings son dobles: un corpus pequeño con páginas reales del manual (sus tipos salen de
temas_manual) y vectores de cinco dimensiones. La búsqueda pasa por el RP.recuperar de siempre.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("PLUMA_SIN_RED", "1")
MATERIAL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MATERIAL))

import numpy as np  # noqa: E402

import config  # noqa: E402
import responder_pluma as RP  # noqa: E402
from tutor import manual  # noqa: E402

# Dimensiones: acentuación, coma, letras, relleno, fuera del curso.
PAGINAS = {
    12: [0.9, 0, 0, 0.44, 0],   # teoría de acentuación
    13: [0.8, 0, 0, 0.6, 0],
    14: [0.7, 0, 0, 0.71, 0],
    15: [0.6, 0, 0, 0.8, 0],
    16: [1, 0, 0, 0.2, 0],      # ejercicios de acentuación: el que más se parece
    80: [0, 1, 0, 0, 0],        # teoría de la coma
    82: [0, 1, 0, 0.1, 0],      # ejercicios de la coma
    127: [0, 0, 1, 0, 0],       # letras: solo ejercicios, sin teoría
    140: [0, 0, 0, 1, 0],       # lectura del anexo
}
DUDAS = {
    "¿Cuándo lleva tilde una palabra aguda?": [1, 0, 0, 0, 0],
    "¿Cuándo va coma antes de pero?": [0, 1, 0, 0, 0],
    "¿Cuándo se escribe b y cuándo v?": [0, 0, 1, 0, 0],
    "¿Cómo se calcula la derivada de una función?": [0, 0, 0, 0, 1],
}


class Embeber:
    """Doble de RP.embeber: guarda lo que se le pidió embeber."""

    def __init__(self):
        self.pedidos = []

    def __call__(self, textos):
        self.pedidos.append(list(textos))
        return [DUDAS[t] for t in textos]


def indice_doble() -> dict:
    corpus = {f"m:p{p}": {"id": f"m:p{p}", "page": p, "title": f"Título {p}", "text": f"Texto de la página {p}."}
              for p in PAGINAS}
    ids = sorted(corpus)
    matriz = np.asarray([PAGINAS[corpus[i]["page"]] for i in ids], dtype=np.float32)
    matriz /= np.linalg.norm(matriz, axis=1, keepdims=True)
    return {"corpus": corpus, "passage_ids": ids, "pmatrix": matriz, "version_indice": "doble"}


def meta(modelo: str = config.MODELO_EMBED, piso=0.369) -> Path:
    ruta = Path(tempfile.mkdtemp()) / "embeddings-meta.json"
    datos = {"modelo": modelo} if piso is None else {"modelo": modelo, "piso": piso}
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    return ruta


def preparar(ruta_meta: Path | None = None) -> Embeber:
    config.CAMINO, config.PREFIJO_EMBED, config.PISO = "dpr", False, ""
    RP._indice = indice_doble()
    RP.embeber = Embeber()
    manual.META = ruta_meta or meta()
    return RP.embeber


def paginas(resultado: dict) -> list[int]:
    return [p["pagina"] for p in resultado.get("paginas", [])]


def prueba_duda_de_teoria_trae_su_teoria() -> None:
    embeber = preparar()
    duda = "¿Cuándo lleva tilde una palabra aguda?"
    hallado = manual.buscar(duda)
    assert hallado["encontrado"] is True
    assert 12 in paginas(hallado) and len(paginas(hallado)) <= 4
    assert 16 not in paginas(hallado), "el ejercicio no acompaña: su teoría llegó"
    assert embeber.pedidos == [[duda]], "se embebe la duda tal cual, una sola vez"
    for pagina in hallado["paginas"]:
        assert set(pagina) == {"id", "pagina", "titulo", "texto", "tipo", "parecido"}
        assert pagina["tipo"] == "teoria" and pagina["parecido"] >= 0.369
    assert paginas(hallado) == [12, 13, 14, 15], "en orden de parecido"


def prueba_otra_materia_no_esta() -> None:
    preparar()
    assert manual.buscar("¿Cómo se calcula la derivada de una función?") == {"encontrado": False}


def prueba_dos_dudas_seguidas_no_se_mezclan() -> None:
    preparar()
    manual.buscar("¿Cuándo lleva tilde una palabra aguda?")
    segunda = manual.buscar("¿Cuándo va coma antes de pero?")
    assert paginas(segunda) == [80], paginas(segunda)


def prueba_ejercicio_acompana_si_falta_su_teoria() -> None:
    preparar()
    hallado = manual.buscar("¿Cuándo se escribe b y cuándo v?")
    assert paginas(hallado) == [127] and hallado["paginas"][0]["tipo"] == "ejercicio"


def prueba_indice_caido_es_error_con_nombre() -> None:
    preparar()
    RP._indice = None
    guardado = RP._corpus_y_pasajes

    def sin_archivo():
        raise FileNotFoundError("extraido/embeddings.json")

    RP._corpus_y_pasajes = sin_archivo
    try:
        manual.buscar("¿Cuándo lleva tilde una palabra aguda?")
    except manual.IndiceCaido:
        return
    finally:
        RP._corpus_y_pasajes = guardado
    raise AssertionError("un índice caído no es una lista vacía")


def prueba_piso_de_otro_modelo_es_error() -> None:
    for ruta in (meta(modelo="otro-modelo"), meta(piso=None)):
        preparar(ruta)
        try:
            manual.buscar("¿Cuándo lleva tilde una palabra aguda?")
        except manual.IndiceCaido:
            continue
        raise AssertionError(f"sin piso válido no se busca: {ruta.read_text()}")


def prueba_teoria_de_tildes() -> None:
    preparar()
    teoria = manual.teoria_de(["acentuacion"])
    assert [p["pagina"] for p in teoria] == [12, 13, 14, 15]
    assert all(p["tipo"] == "teoria" and p["texto"] == f"Texto de la página {p['pagina']}." for p in teoria)
    assert [p["pagina"] for p in manual.teoria_de(["coma", "acentuacion"])] == [12, 13, 14, 15, 80], "en orden"


if __name__ == "__main__":
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    for prueba in pruebas:
        prueba()
        print("ok", prueba.__name__)
    print(f"{len(pruebas)} pruebas de la tarea 05")
