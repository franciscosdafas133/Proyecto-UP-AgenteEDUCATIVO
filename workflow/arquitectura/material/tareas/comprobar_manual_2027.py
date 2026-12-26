#!/usr/bin/env python3
"""Comprueba que el tutor usa el manual 2027-0 completo, sin red.

Verifica:
- índice activo en extraido/ (152 fragmentos, páginas 5–156, versión 2027-0-openai, piso 0,369);
- corpus viejo resguardado en extraido/2026-1/;
- curso.json, temas-manual.json y simulador_carga.py alineados al manual 2027-0;
- límites de texto por página que no recortan ninguna página del manual;
- título «Página N» oculto al modelo;
- sin menciones al «cierre» del párrafo analizante;
- prácticas (lecturas, repaso, estructura) y variantes-coloquial.json sostenidas en el manual 2027-0.
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

os.environ["PLUMA_SIN_RED"] = "1"
ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent.parent.parent
sys.path.insert(0, str(ROOT))

import agente  # noqa: E402
import citas  # noqa: E402
import config  # noqa: E402
import flujo  # noqa: E402
import foto  # noqa: E402
import indice_meta as im  # noqa: E402
import medir_indice as MI  # noqa: E402
import responder_pluma as RP  # noqa: E402
import revision_manual  # noqa: E402
import simulador_carga  # noqa: E402
import socratico  # noqa: E402
import temas_manual  # noqa: E402

EXTRAIDO = ROOT / "extraido"
PRACTICAS = ROOT / "practicas" / "nivelacion-lenguaje"


def _norm(texto: str) -> str:
    return " ".join(texto.split())


def _items_banco(banco: dict) -> list[dict]:
    items = []
    for caso in banco["casos"]:
        items.append(caso["principal"])
        items.append(caso["comprobacion"])
    items.append(banco["cierre"])
    return items


def probar_indice_y_config() -> dict[int, dict]:
    assert config.INDICE_VERSION == "2027-0-openai", config.INDICE_VERSION
    corpus = [json.loads(ln) for ln in (EXTRAIDO / "corpus-grafo.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
    pasajes = [json.loads(ln) for ln in (EXTRAIDO / "pasajes.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
    corpus_2027 = [json.loads(ln) for ln in (EXTRAIDO / "2027-0" / "corpus-grafo.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert corpus == pasajes == corpus_2027
    assert len(corpus) == 152
    assert [f["page"] for f in corpus] == list(range(5, 157))
    assert max(f["page"] for f in corpus) == 156

    viejo = [json.loads(ln) for ln in (EXTRAIDO / "2026-1" / "corpus-grafo.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(viejo) == 194

    manifiesto = json.loads((EXTRAIDO / "manifiesto-indice.json").read_text(encoding="utf-8"))
    assert manifiesto == json.loads((EXTRAIDO / "2027-0" / "manifiesto-indice.json").read_text(encoding="utf-8"))
    assert manifiesto["version"] == "2027-0-openai"
    entrada = next(a for a in manifiesto["archivos"] if a["ruta"] == "embeddings.json")
    assert entrada["sha256"].startswith("5bfaa004")

    meta = json.loads((EXTRAIDO / im.META).read_text(encoding="utf-8"))
    assert meta == json.loads((EXTRAIDO / "2027-0" / im.META).read_text(encoding="utf-8"))
    medicion = json.loads((EXTRAIDO / "2027-0" / "eval" / "medicion.json").read_text(encoding="utf-8"))
    piso_esperado, _, _ = MI.calcular_piso(medicion["filas"], medicion["filas_fuera"])
    assert meta["piso"] == medicion["piso"] == piso_esperado == 0.369, (meta["piso"], medicion["piso"], piso_esperado)
    assert medicion["cumple"] is True

    curso = json.loads((REPO / "chat-ia" / "lib" / "curso.json").read_text(encoding="utf-8"))
    assert curso["material"] == "material-nivelacion-2027-0"
    por_tema = {t["id"]: t for t in curso["temas"]}
    assert (por_tema["lecturas"]["desde"], por_tema["lecturas"]["hasta"]) == (134, 144)
    assert (por_tema["repaso"]["desde"], por_tema["repaso"]["hasta"]) == (145, 156)
    assert max(t["hasta"] for t in curso["temas"]) == 156

    temas_guardados = json.loads((EXTRAIDO / "temas-manual.json").read_text(encoding="utf-8"))
    assert temas_guardados == temas_manual.construir(), "temas-manual.json desactualizado"
    assert max(t["paginas"][1] for t in temas_guardados) == 156
    assert simulador_carga.PASAJE in {f["id"] for f in corpus}
    return {f["page"]: f for f in corpus}


def probar_limites_y_titulos(por_pagina: dict[int, dict]) -> None:
    mas_larga = max(por_pagina.values(), key=lambda f: len(f["text"]))
    assert agente.MAX_TEXTO_PAGINA >= 3600 and agente.MAX_TEXTO_PAGINA > len(mas_larga["text"])
    assert flujo.MAX_TEXTO_MANUAL >= 3600 and flujo.MAX_TEXTO_MANUAL > len(mas_larga["text"])

    esperado_texto = _norm(mas_larga["text"])
    bloque = agente._bloque([mas_larga], 1)
    assert esperado_texto in bloque, "agente._bloque recortó la página más larga"

    previo = RP.indice
    try:
        RP.indice = lambda: {"corpus": {mas_larga["id"]: mas_larga}}
        assert esperado_texto in agente.manual_del_ejercicio({"pasajes": [mas_larga["id"]]})
        assert esperado_texto in flujo.manual_de_la_tarea({"pasajes": [{"id": mas_larga["id"], "score": 0.9}]}, "ejercicio")
    finally:
        RP.indice = previo

    assert RP.titulo_visible("Página 5") == ""
    assert RP.titulo_visible("Página 22") == ""
    assert RP.titulo_visible("I. PÁRRAFO") == "I. PÁRRAFO"

    sin_encabezado = por_pagina[9]
    assert sin_encabezado["title"] == "Página 5"
    assert "Página 5" not in flujo.titulo_para_modelo(sin_encabezado)
    bloque_sin = agente._bloque([sin_encabezado], 1)
    assert "Página 5" not in bloque_sin and "[P1] página 9" in bloque_sin

    con_encabezado = por_pagina[7]
    assert con_encabezado["title"] in flujo.titulo_para_modelo(con_encabezado)
    assert con_encabezado["title"] in agente._bloque([con_encabezado], 1)

    prep = RP.preparar(
        [{"role": "user", "content": "¿Qué dice la página 9?"}],
        [{"passage_id": sin_encabezado["id"], "page": 9, "title": "Página 5", "text": sin_encabezado["text"], "score": 0.9}],
    )
    assert "Página 5" not in json.dumps(prep["contenidos"], ensure_ascii=False)

    corpus_por_id = {f["id"]: f for f in por_pagina.values()}
    todos = socratico.pasajes_tema(corpus_por_id, 5, 156, tope=10**9)
    assert len(todos) == 152
    assert all(not re.fullmatch(r"Página\s+\d+", p["title"]) for p in todos)
    rango_estructura = {p["page"]: p for p in socratico.pasajes_tema(corpus_por_id, 5, 11)}
    assert rango_estructura[8]["title"] == "" and rango_estructura[9]["title"] == ""
    assert rango_estructura[7]["title"] == con_encabezado["title"]

    pedidos_foto = []

    def generar_foto(sistema: str, pedido: str, esquema=None) -> str:
        pedidos_foto.append(pedido)
        return json.dumps({"cumple": True, "observaciones": []} if "criterios" in pedido else {"errores": []})

    foto.revisar(
        "La lectura mejora la redacción universitaria. Además amplía el vocabulario académico.",
        "estructura",
        generar_foto,
        corpus_por_id,
    )
    pedido_rev = next(p for p in pedidos_foto if '"manual"' in p)
    assert "Página 4" not in pedido_rev and "Página 5" not in pedido_rev
    assert con_encabezado["title"] in pedido_rev


def probar_sin_cierre() -> None:
    assert "cierre" not in {c["id"] for c in revision_manual.CRITERIOS}
    assert not revision_manual.criterio_valido("cierre", 7)
    assert len(revision_manual.rubrica_redaccion()) == 3
    parrafo = (
        "La lectura constante mejora la redacción universitaria. "
        "En primer lugar, amplía el vocabulario académico. "
        "Además, facilita la organización de las ideas. "
        "También permite comparar argumentos distintos. "
        "Por último, ayuda a revisar la claridad del texto."
    )
    textos = [
        " ".join(revision_manual.rubrica_redaccion()),
        revision_manual.porque_cumple(parrafo),
        revision_manual.instruccion_revision(),
        revision_manual.nota_criterios(parrafo, ["revisa mi párrafo"]),
        RP.PLUMA,
        agente.AGENTE,
    ]
    for texto in textos:
        assert not re.search(r"\bcierre\b|cierra el p[aá]rrafo", texto, re.I), texto[:160]

    for nombre, prompt in (("AGENTE", agente.AGENTE), ("PLUMA", RP.PLUMA)):
        bajo = prompt.casefold()
        assert "anuncia una cantidad" in bajo and "no completes lo que falta" in bajo, nombre
        assert "no repitas la cantidad equivocada" in bajo, nombre
        assert "tres partes" not in bajo, nombre

    bajo_agente = agente.AGENTE.casefold()
    assert "busca una vez en el manual" in bajo_agente
    assert "responde solo con lo que dice esa página, sin ampliarlo" in bajo_agente
    assert "no busca en el manual" in bajo_agente


def probar_practicas_y_variantes(por_pagina: dict[int, dict]) -> None:
    for nombre, esperado_rango in (("lecturas", (134, 144)), ("repaso", (145, 156)), ("estructura", (5, 11))):
        banco = json.loads((PRACTICAS / f"{nombre}.json").read_text(encoding="utf-8"))
        assert (banco["tema"]["desde"], banco["tema"]["hasta"]) == esperado_rango, nombre
        for item in _items_banco(banco):
            pag = item["pagina"]
            assert esperado_rango[0] <= pag <= esperado_rango[1], (nombre, pag)
            assert pag in por_pagina, (nombre, pag)
            assert _norm(item["frase"]) in _norm(por_pagina[pag]["text"]), (nombre, pag, item["frase"])
            assert socratico.problemas_item(item) == [], (nombre, socratico.problemas_item(item))

    lecturas_txt = (PRACTICAS / "lecturas.json").read_text(encoding="utf-8")
    for prohibido in ("Copérnico", "Harari", "Texto 11", "Texto 19", "página 145", "página 155", "página 156"):
        assert prohibido not in lecturas_txt, prohibido

    repaso_txt = (PRACTICAS / "repaso.json").read_text(encoding="utf-8")
    assert '"pagina": 160' not in repaso_txt and '"pagina": 165' not in repaso_txt and "161…" not in repaso_txt

    estructura = json.loads((PRACTICAS / "estructura.json").read_text(encoding="utf-8"))
    for item in _items_banco(estructura):
        crudo = json.dumps(item, ensure_ascii=False).casefold()
        assert "cierre" not in crudo and "tres partes" not in crudo, item["pregunta"]

    variantes = json.loads((EXTRAIDO / "eval" / "variantes-coloquial.json").read_text(encoding="utf-8"))["items"]
    dentro, _ = MI.preguntas(EXTRAIDO / "2027-0")
    assert [v["id"] for v in variantes] == [q["id"] for q in dentro]
    assert "E17" not in {v["id"] for v in variantes}
    for v in variantes:
        q = v["q"].casefold()
        assert "tres partes" not in q and "cierre" not in q, v


def probar_erratas(por_pagina: dict[int, dict]) -> None:
    ruta_erratas = EXTRAIDO / "erratas.json"
    erratas = json.loads(ruta_erratas.read_text(encoding="utf-8"))
    assert len(erratas) == 1, erratas
    primera = erratas[0]
    assert primera["pagina"] == 7
    assert primera["texto_literal"] == "que presenten tres partes:"
    assert primera["texto_corregido"] == "que presenten estas partes:"
    assert str(primera.get("motivo") or "").strip()

    # El archivo del corpus no cambia: la errata se aplica en memoria tras validar huellas.
    assert "que presenten\ntres partes:" in por_pagina[7]["text"]
    assert "que presenten estas partes:" not in por_pagina[7]["text"]

    # Docker copia workflow/arquitectura/material/ y .dockerignore no excluye erratas.json.
    assert "COPY workflow/arquitectura/material/ /opt/pluma/" in (REPO / "Dockerfile").read_text(encoding="utf-8")
    dockerignore = (REPO / ".dockerignore").read_text(encoding="utf-8")
    assert "erratas.json" not in dockerignore

    # Todos los caminos (indice() para chat/juez/práctica/citas y _corpus_y_pasajes() para foto/quiz) leen lo mismo.
    previo = RP._indice
    RP._indice = None
    try:
        corpus_indice = RP.indice()["corpus"]
    finally:
        RP._indice = previo
    corpus_directo = RP._corpus_y_pasajes()[0]
    for nombre, corpus in (("indice", corpus_indice), ("_corpus_y_pasajes", corpus_directo)):
        p7 = next(v for v in corpus.values() if v["page"] == 7)
        assert "que presenten estas partes:" in p7["text"], nombre
        assert "tres partes" not in p7["text"], nombre

    p7 = next(v for v in corpus_indice.values() if v["page"] == 7)
    assert "que presenten estas partes:" in agente._bloque([p7], 1)
    assert "tres partes" not in agente._bloque([p7], 1)
    pasajes_soc = {p["page"]: p for p in socratico.pasajes_tema(corpus_indice, 5, 11)}
    assert "que presenten estas partes:" in pasajes_soc[7]["text"]
    assert "tres partes" not in pasajes_soc[7]["text"]
    cuerpo_ok, quitadas_ok = citas.quitar_sin_respaldo("El manual indica «que presenten estas partes» (p. 7).", [p7], [])
    assert "(p. 7)" in cuerpo_ok and not quitadas_ok
    cuerpo_mal, quitadas_mal = citas.quitar_sin_respaldo("El manual indica «que presenten tres partes» (p. 7).", [p7], [])
    assert "(p. 7)" not in cuerpo_mal and quitadas_mal

    # Las huellas se comprueban sobre el texto original, antes de aplicar la errata.
    vistos = []
    with patch.object(im, "comprobar", lambda corpus, emb, ruta: vistos.append(
            next(v["text"] for v in corpus.values() if v["page"] == 7))):
        RP._corpus_y_pasajes()
    assert len(vistos) == 1 and "que presenten\ntres partes:" in vistos[0], vistos

    # Si el texto literal ya no está en la página o falta el archivo, la carga falla con un mensaje claro.
    with tempfile.TemporaryDirectory() as tmp:
        mal_texto = Path(tmp) / "erratas.json"
        mal_texto.write_text(json.dumps([{**primera, "texto_literal": "texto que ya no existe:"}]), encoding="utf-8")
        try:
            RP.aplicar_erratas({p7["id"]: dict(por_pagina[7])}, mal_texto)
            raise AssertionError("debía fallar si el texto literal no está en la página")
        except im.IndiceInvalido as exc:
            assert "p. 7" in str(exc) and "texto que ya no existe:" in str(exc), str(exc)
        try:
            RP.aplicar_erratas({p7["id"]: dict(por_pagina[7])}, Path(tmp) / "no-existe.json")
            raise AssertionError("debía fallar si falta erratas.json")
        except im.IndiceInvalido as exc:
            assert "falta" in str(exc), str(exc)


def main() -> None:
    por_pagina = probar_indice_y_config()
    probar_limites_y_titulos(por_pagina)
    probar_sin_cierre()
    probar_erratas(por_pagina)
    probar_practicas_y_variantes(por_pagina)
    print("manual 2027-0: índice (152 págs., piso 0.369), erratas, límites (3600), sin «Página N», sin cierre, prácticas y variantes ok")


if __name__ == "__main__":
    main()
