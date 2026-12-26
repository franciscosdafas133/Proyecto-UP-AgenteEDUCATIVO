#!/usr/bin/env python3
"""Índice del manual 2027-0, sin red: páginas, fragmentos, preguntas de control y los dos programas.

El PDF y embeddings.json no están en git; si además faltan los metadatos o la medición, dice qué no pudo comprobar y no falla.

    python3 tareas/comprobar_indice_2027.py [manual.pdf]   # con el PDF y pypdf, vuelve a extraer y compara
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["PLUMA_SIN_RED"] = "1"

import config
import construir_indice as CI
import error_proveedor
import indice_meta as im
import medir_indice as MI
import proveedor_openai as PO
import segmentar_pasajes as SP

EXTRAIDO = ROOT / "extraido"
TESTIGO = {"I. PÁRRAFO": 1, "III. ESTRUCTURA DE PÁRRAFO ANALIZANTE": 3, "IV. TILDE DIACRÍTICA": 10, "EJERCICIOS DE REPASO": 141}


def huellas() -> dict[str, str]:
    return {str(r.relative_to(EXTRAIDO)): im.sha256_archivo(r) for r in sorted(EXTRAIDO.rglob("*")) if r.is_file()}


def callado(funcion, *args):
    with contextlib.redirect_stdout(io.StringIO()):
        return funcion(*args)


def falla(tipo, funcion, *args) -> str:
    try:
        callado(funcion, *args)
    except tipo as exc:
        return str(exc)
    raise AssertionError(f"{funcion.__name__} tenía que fallar")


# ---------- lo versionado ----------

def probar_paginas() -> None:
    paginas = CI.leer_filas(CI.CARPETA / "paginas.jsonl")
    assert [p["page"] for p in paginas] == list(range(1, 157)), "tienen que ser 156 páginas en orden"
    for p in paginas[4:]:
        assert CI.impresa(p) == p["page"] - 4

    corpus = CI.leer_filas(CI.CARPETA / "corpus-grafo.jsonl")
    esperado, fuera = CI.fragmentos(paginas)
    assert corpus == esperado, "corpus-grafo.jsonl no sale de paginas.jsonl: corre construir_indice.py partir"
    descartes = json.loads((CI.CARPETA / "paginas-descartadas.json").read_text(encoding="utf-8"))["paginas"]
    assert descartes == fuera
    assert {d["page"]: d["motivo"] for d in descartes} == {1: "sin_numero_impreso", 2: "sin_numero_impreso",
                                                          3: "sin_numero_impreso", 4: "vacia"}
    assert len(corpus) == 152 and [f["page"] for f in corpus] == list(range(5, 157)), "debe haber 152 fragmentos, uno por página"
    assert len({f["id"] for f in corpus}) == len(corpus)
    for f, p in zip(corpus, paginas[4:], strict=True):
        assert f["page"] == p["page"] and f["page_impresa"] == p["page"] - 4 and f["id"].split(":")[1] == f"p{p['page']}"
        # Toda la página en un solo fragmento, en su orden y con sus saltos de línea.
        assert f["text"] == CI.limpiar(p["text"]), f"página {p['page']}"
        assert SP.words(f["text"]) == SP.words(p["text"]), f"página {p['page']}"
        assert [SP.words(ln) for ln in f["text"].splitlines() if ln.strip()] == [
            SP.words(ln) for ln in p["text"].splitlines() if ln.strip()
        ], f"saltos de línea alterados en página {p['page']}"
    # embedir corta en 8000 caracteres: un fragmento más largo perdería texto.
    assert max(len(im.texto_pasaje(f)) for f in corpus) <= 8000

    por_pagina = {f["page"]: f for f in corpus}
    for trozo in ("NORMATIVA", "✗", "✓", "dado a lo ocurrido", "dado lo ocurrido", "conlleva a eso", "conlleva eso"):
        assert trozo in por_pagina[72]["text"], f"página 72 sin «{trozo}»"
    for trozo in (
        "3. Identifique los errores de los párrafos propuestos a continuación:",
        "a) En primer lugar,",
        "b) La expansión del universo",
    ):
        assert trozo in por_pagina[8]["text"], f"página 8 sin «{trozo}»"

    # Títulos reales o «Página N» (impresa), sin frases cortadas, líneas de tabla ni números de nota al pie.
    for f in corpus:
        assert f["title"] and len(f["title"]) <= 85 and f["title"][-1] not in ".,;:?!", f["id"]
        assert not re.search(r"[A-Za-zÁÉÍÓÚÑÜáéíóúñü\)]\d+\b", f["title"]), f"nota al pie en {f['id']}: {f['title']!r}"
    assert por_pagina[6]["title"] == "Subordinación"
    assert por_pagina[7]["title"] == "III. ESTRUCTURA DE PÁRRAFO ANALIZANTE"
    assert por_pagina[9]["title"] == "Página 5"
    assert por_pagina[13]["title"] == "III. PALABRAS COMPUESTAS"
    assert por_pagina[14]["title"] == "IV. TILDE DIACRÍTICA"
    assert por_pagina[26]["title"] == "Página 22"
    assert por_pagina[51]["title"] == "VERBO"
    assert por_pagina[92]["title"] == "VI. ORACIONES UNIMEMBRES"
    assert por_pagina[134]["title"] == "LOS NÚMEROS ROMANOS: ORIGEN, CARACTERÍSTICAS Y VIGENCIA"

    assert CI.titulo("Uno podría\ndecir que el tiempo tiene su origen.", 2) == "Página 2"
    assert CI.titulo("cooperación internacional en la investigación\ncientífica.", 5) == "Página 5"
    assert CI.titulo("Hiatos\nsecuencia de\ndos vocales", 9) == "Página 9"
    assert CI.titulo("a) Calificativos. Indican cualidades:\nalta mujer oscuro concepto", 22) == "Página 22"
    assert CI.titulo("IV. TILDE DIACRÍTICA\nLa tilde diacrítica distingue palabras.", 10) == "IV. TILDE DIACRÍTICA"
    assert CI.titulo("TEXTO 1\nLOS NÚMEROS ROMANOS\nDesde hace siglos.", 130) == "LOS NÚMEROS ROMANOS"
    assert CI.titulo("Preguntas sobre la forma\n¿Cuántos párrafos?\nIII. ESTRUCTURA DE PÁRRAFO ANALIZANTE\nEn este curso.", 3) == "III. ESTRUCTURA DE PÁRRAFO ANALIZANTE"
    assert CI.titulo("2. Oración compuesta por subordinación1\n• conjunciones subordinantes", 88) == "2. Oración compuesta por subordinación"
    assert CI.titulo("a) Calificativos.\nIII. GRADOS\n3 Nota al pie\n22", 22) == "Página 22"

    for titulo, impresa in TESTIGO.items():
        assert {f["page_impresa"] for f in corpus if titulo in f["text"].split("\n")} == {impresa}, titulo
    print(f"156 páginas; {len(corpus)} fragmentos con {sum(f['words'] for f in corpus)} palabras; testigos 3, 10 y 141")


def probar_preguntas() -> None:
    corpus = im.leer_corpus(CI.CARPETA / "corpus-grafo.jsonl")
    filas = [f for nombre, _ in MI.PREGUNTAS for f in CI.leer_filas(CI.CARPETA / nombre)]
    dentro, _ = MI.preguntas(CI.CARPETA)
    assert len(dentro) == 41 and sum(f["sin_soporte"] for f in filas) == 7
    assert len({f["id"] for f in filas}) == len(filas) and "E17" not in {f["id"] for f in filas}
    for f in filas:
        assert bool(f["soporte"]) != f["sin_soporte"] and set(f["soporte"]) == set(f["anclas"]), f["id"]
        for pid, ancla in f["anclas"].items():
            assert ancla and ancla in corpus[pid]["text"], f"{f['id']}: «{ancla}» no está en {pid}"
        texto = json.dumps(f, ensure_ascii=False).casefold()
        assert "tres partes" not in texto and "cierre" not in texto, f["id"]
    print("41 preguntas de control con su texto en el fragmento; 7 sin soporte")


def probar_cumple() -> None:
    ok = [{"entre_5": True}, {"entre_5": True}]
    un_fallo = [{"entre_5": False}, {"entre_5": True}]
    dos_fallos = [{"entre_5": False}, {"entre_5": False}]
    conocida = next(iter(MI.FUERA_CONOCIDAS))
    fuera_ok = [{"pregunta": "otra", "pasa": False}]
    solo_conocida = [{"pregunta": conocida, "pasa": True}, *fuera_ok]
    otra_pasa = [{"pregunta": "otra pregunta", "pasa": True}]

    assert MI.cumple_medicion(ok, fuera_ok)
    assert MI.cumple_medicion(ok, solo_conocida)
    assert MI.cumple_medicion(un_fallo, solo_conocida)
    assert not MI.cumple_medicion(ok, otra_pasa)
    assert not MI.cumple_medicion(ok, solo_conocida + otra_pasa)
    assert not MI.cumple_medicion(dos_fallos, fuera_ok)


def probar_pdf(pdf: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        callado(CI.extraer, pdf, Path(tmp))
        for nombre in ("paginas.jsonl", "fuente.json"):
            assert (Path(tmp) / nombre).read_bytes() == (CI.CARPETA / nombre).read_bytes(), nombre
    print("el PDF da el mismo texto")


# ---------- los programas, en una carpeta temporal y con embeddings simulados ----------

def vector(texto: str) -> list[float]:
    """Vector fijo por texto. Las primeras posiciones cuentan letras, para que dos textos se parezcan más o menos."""
    v = [0.0] * config.DIMENSIONES
    v[int(hashlib.sha256(texto.encode()).hexdigest(), 16) % (config.DIMENSIONES - 200) + 200] = 5.0
    for letra in texto:
        v[ord(letra) % 200] += 1.0
    return v


def probar_programas() -> None:
    antes, embedir, pypdf = huellas(), PO.embedir, sys.modules.get("pypdf")
    pedidos: list[list[str]] = []
    cortar_en = 0

    def simulado(textos, modelo, dimensiones):
        assert (modelo, dimensiones) == ("text-embedding-3-large", 3072)
        if cortar_en and len(pedidos) == cortar_en:
            raise error_proveedor.ErrorProveedor("corte de prueba")
        pedidos.append(list(textos))
        return [vector(t) for t in textos]

    try:
        with tempfile.TemporaryDirectory() as tmp:
            carpeta = Path(tmp) / "2027-0"
            paginas = CI.leer_filas(CI.CARPETA / "paginas.jsonl")[:40]
            pdf = Path(tmp) / "manual.pdf"
            pdf.write_bytes(b"pdf de prueba")
            lector = types.SimpleNamespace(pages=[types.SimpleNamespace(extract_text=lambda p=p: p["text"]) for p in paginas])
            sys.modules["pypdf"] = types.SimpleNamespace(PdfReader=lambda _: lector, __version__="prueba")
            callado(CI.extraer, pdf, carpeta)
            assert CI.leer_filas(carpeta / "paginas.jsonl") == paginas
            callado(CI.partir, carpeta)
            corpus = CI.leer_filas(carpeta / "corpus-grafo.jsonl")
            total = len(corpus)
            assert total == 36

            # Sin red se niega y no deja nada a medias.
            previos = {r.name for r in carpeta.iterdir()}
            falla(error_proveedor.ErrorProveedor, CI.calcular, carpeta)
            assert {r.name for r in carpeta.iterdir()} == previos

            # Con otro modelo se niega antes de llamar.
            PO.embedir = simulado
            for nombre, valor in (("MODELO_EMBED", "otro"), ("DIMENSIONES", 768), ("PROVEEDOR", "gemini"), ("PREFIJO_EMBED", True)):
                bueno = getattr(config, nombre)
                setattr(config, nombre, valor)
                try:
                    assert "config.py" in falla(SystemExit, CI.calcular, carpeta)
                finally:
                    setattr(config, nombre, bueno)
            assert not pedidos

            # Corte en la tercera llamada, con la última línea a medias: sigue con lo que falta.
            cortar_en = 2
            falla(error_proveedor.ErrorProveedor, CI.calcular, carpeta)
            parcial = carpeta / "embeddings-parcial.jsonl"
            hechos = len(parcial.read_text(encoding="utf-8").splitlines())
            assert not (carpeta / "embeddings.json").exists() and not (carpeta / "manifiesto-indice.json").exists()
            parcial.write_bytes(parcial.read_bytes()[:-500])
            cortar_en, pedidos[:] = 0, []
            callado(CI.calcular, carpeta)
            assert sum(map(len, pedidos)) == total - hechos + 1
            validar(carpeta)

            # Repetir no llama. Un fragmento que cambió se recalcula, solo ese, y se pierde el piso viejo.
            assert falla(SystemExit, MI.medir, Path(tmp)).startswith("Falta ")
            for nombre, campo in MI.PREGUNTAS:
                (carpeta / nombre).parent.mkdir(exist_ok=True)
                CI.escribir_filas(carpeta / nombre, [{"id": nombre, campo: corpus[5]["text"], "sin_soporte": False,
                                                      "soporte": [corpus[5]["id"]]}])
            pedidos.clear()
            callado(MI.medir, carpeta)
            assert len(pedidos) == 1 and len(set(pedidos[0])) == len(pedidos[0]), "una sola llamada, sin repetir"
            medicion = validar(carpeta, piso=True)
            assert medicion["curso"] == {"n": 3, "entre_5": 3, "primera": 3}
            # Hallazgo 3: validar debe rechazar una medición falsa (entre_5, primera y pasa).
            ruta_med = carpeta / "eval" / "medicion.json"
            buena = ruta_med.read_text(encoding="utf-8")
            for esperado, mutar in (
                ("entre_5", lambda m: m["filas"][0].update(paginas=[999, 998, 997, 996, 995], primera=False)),
                ("primera", lambda m: m["filas"][0].update(paginas=[999, *m["filas"][0]["paginas"][:4]])),
                ("pasa", lambda m: m["filas_fuera"][0].update(pasa=not m["filas_fuera"][0]["pasa"])),
            ):
                falsa = json.loads(buena)
                mutar(falsa)
                CI.escribir_json(ruta_med, falsa)
                assert esperado in falla(AssertionError, validar, carpeta, True)
            ruta_med.write_text(buena, encoding="utf-8")
            (carpeta / "embeddings.json").rename(carpeta / "embeddings.json.bak")
            pedidos.clear()
            callado(MI.recalcular_piso, carpeta)
            assert not pedidos, "recalcular_piso no debe llamar a OpenAI"
            validar(carpeta, piso=True)
            (carpeta / "embeddings.json.bak").rename(carpeta / "embeddings.json")
            pedidos.clear()
            callado(CI.calcular, carpeta)
            assert not pedidos
            validar(carpeta, piso=True)
            corpus[0]["text"] += " texto nuevo"
            CI.escribir_filas(carpeta / "corpus-grafo.jsonl", corpus)
            callado(CI.calcular, carpeta)
            assert pedidos == [[im.texto_pasaje(corpus[0])]]
            validar(carpeta)
            assert "piso" not in json.loads((carpeta / im.META).read_text(encoding="utf-8"))
            assert not list(carpeta.rglob("*.tmp"))
    finally:
        PO.embedir = embedir
        sys.modules.pop("pypdf", None)
        if pypdf:
            sys.modules["pypdf"] = pypdf
    assert huellas() == antes, "los programas escribieron en extraido/"
    print("programas: siguen tras un corte, recalculan solo lo que cambió y no escriben fuera de su carpeta")


# ---------- el índice, si ya se calculó ----------

def validar(carpeta: Path, piso: bool = False) -> dict | None:
    """Corpus, vectores, metadatos y manifiesto hablan del mismo índice. Devuelve la medición, si se pide."""
    corpus = im.leer_corpus(carpeta / "corpus-grafo.jsonl")
    meta = json.loads((carpeta / im.META).read_text(encoding="utf-8"))
    manifiesto = json.loads((carpeta / "manifiesto-indice.json").read_text(encoding="utf-8"))
    actual = json.loads((EXTRAIDO / "manifiesto-indice.json").read_text(encoding="utf-8"))
    assert set(manifiesto) == set(actual) and all(set(a) == {"ruta", "sha256", "bytes", "obligatorio"} for a in manifiesto["archivos"])
    assert manifiesto["version"] == CI.VERSION != "2026-12-18-openai"
    entrada = next(a for a in manifiesto["archivos"] if a["ruta"] == "embeddings.json")
    assert entrada["obligatorio"] and entrada["sha256"] == meta["embeddings_sha256"]
    assert (meta["modelo"], meta["dimensiones"]) == ("text-embedding-3-large", 3072)
    assert meta["pasajes"] == {pid: im.huella(im.texto_pasaje(f)) for pid, f in corpus.items()}
    ruta = carpeta / "embeddings.json"
    if ruta.is_file():
        assert ruta.stat().st_size == entrada["bytes"]
        im.comprobar(corpus, json.loads(ruta.read_text(encoding="utf-8")), ruta)
    if not piso:
        return None
    medicion = json.loads((carpeta / "eval" / "medicion.json").read_text(encoding="utf-8"))
    assert medicion["embeddings_sha256"] == meta["embeddings_sha256"] == entrada["sha256"], "la medición es de otro índice"
    assert medicion["piso"] == meta["piso"] == MI.calcular_piso(medicion["filas"], medicion["filas_fuera"])[0]
    dentro, fuera = MI.preguntas(carpeta)
    assert [{k: f[k] for k in ("id", "pregunta", "soporte")} for f in medicion["filas"]] == dentro, "la medición es de otras preguntas"
    assert [f["pregunta"] for f in medicion["filas_fuera"]] == fuera + MI.FUERA_MEDIR, "la medición es de otras preguntas de fuera"
    for f in medicion["filas"]:
        oro = {corpus[s]["page"] for s in f["soporte"]}
        paginas = f["paginas"]
        assert paginas and len(paginas) <= 5 and len(set(paginas)) == len(paginas), f["id"]
        assert f["entre_5"] is bool(oro & set(paginas)), f"entre_5 no coincide en {f['id']}"
        assert f["primera"] is (paginas[0] in oro), f"primera no coincide en {f['id']}"
    for f in medicion["filas_fuera"]:
        assert f["pasa"] is (f["parecido"] >= medicion["piso"]), f"pasa no coincide en {f['pregunta']}"
    assert medicion["curso"] == {
        "n": len(medicion["filas"]),
        "entre_5": sum(f["entre_5"] for f in medicion["filas"]),
        "primera": sum(f["primera"] for f in medicion["filas"]),
    }
    assert medicion["fuera"] == {
        "n": len(medicion["filas_fuera"]),
        "pasan": sum(f["pasa"] for f in medicion["filas_fuera"]),
    }
    assert medicion["cumple"] is MI.cumple_medicion(medicion["filas"], medicion["filas_fuera"])
    return medicion


def main() -> None:
    probar_paginas()
    probar_preguntas()
    probar_cumple()
    probar_programas()
    if len(sys.argv) > 1:
        probar_pdf(Path(sys.argv[1]))
    else:
        print("SIN COMPROBAR: la extracción desde el PDF, que no está en git")

    generados = [CI.CARPETA / r for r in ("embeddings.json", im.META, "manifiesto-indice.json", "eval/medicion.json")]
    if not any(r.is_file() for r in generados):
        print("SIN COMPROBAR: faltan los embeddings y la medición (corre construir_indice.py calcular y medir_indice.py)")
        return
    tiene_medicion = (CI.CARPETA / "eval" / "medicion.json").is_file()
    medicion = validar(CI.CARPETA, piso=tiene_medicion)
    if not (CI.CARPETA / "embeddings.json").is_file():
        print("SIN COMPROBAR: embeddings.json no está aquí; solo se vieron sus metadatos")
    if not tiene_medicion:
        print("SIN COMPROBAR: falta eval/medicion.json (corre medir_indice.py)")
        return
    assert medicion and medicion["cumple"], "la medición no cumple"
    print(f"medición: {medicion['curso']} · fuera {medicion['fuera']} · piso {medicion['piso']} · CUMPLE")


if __name__ == "__main__":
    main()
