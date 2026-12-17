#!/usr/bin/env python3
"""Vectores atados a su texto, modelo y dimensión (ING-03), sin red.

La reanudación de calcular_embeddings.py recalcula un vector si cambió el texto del pasaje, el modelo o la
dimensión; el índice local (194 pasajes, 768 dimensiones) carga y pasa la validación de indice_meta.py.
"""

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import calcular_embeddings as ce
import config
import indice_meta as im

ROOT = Path(__file__).resolve().parent.parent
DIM = config.DIMENSIONES_INDICE


def vector(x: float) -> list[float]:
    return [x] * DIM


def probar_reanudacion() -> None:
    trabajos = [("passage", "p1", "Título\ntexto nuevo"), ("passage", "p2", "Título\notro"), ("entity", "casa", "casa")]
    with tempfile.TemporaryDirectory() as tmp:
        parcial = Path(tmp) / "parcial.jsonl"
        filas = [
            # p1 se codificó con el texto anterior: se recalcula.
            {"kind": "passage", "key": "p1", **ce.firma("Título\ntexto viejo"), "values": vector(0.1)},
            # p2 coincide en texto, modelo y dimensión: se reutiliza.
            {"kind": "passage", "key": "p2", **ce.firma("Título\notro"), "values": vector(0.2)},
            # Fila antigua sin huella: no hay cómo saber de qué texto es; se recalcula.
            {"kind": "entity", "key": "casa", "values": vector(0.3)},
            # Un id que ya no existe no vuelve al índice.
            {"kind": "passage", "key": "p9", **ce.firma("Título\nborrado"), "values": vector(0.4)},
        ]
        parcial.write_text("\n".join(json.dumps(f) for f in filas) + "\n", encoding="utf-8")
        done = ce.reutilizables(parcial, trabajos)
        assert set(done) == {("passage", "p2")}, sorted(done)
        # Otro modelo u otra dimensión: tampoco se reutiliza.
        otro = {**filas[1], "modelo": "otro-modelo"}
        corta = {**filas[1], **{"dimensiones": DIM // 2}, "values": [0.2] * (DIM // 2)}
        for fila in (otro, corta):
            parcial.write_text(json.dumps(fila) + "\n", encoding="utf-8")
            assert ce.reutilizables(parcial, trabajos) == {}
    payload = ce.armar(trabajos, {("passage", "p1"): vector(1), ("passage", "p2"): vector(1),
                                  ("entity", "casa"): vector(1), ("passage", "p9"): vector(1)})
    assert set(payload["passage"]) == {"p1", "p2"} and payload["model"] == ce.MODEL and payload["dimensiones"] == DIM


def probar_validacion() -> None:
    corpus = {"p1": {"title": "T", "text": "uno"}, "p2": {"title": "T", "text": "dos"}}
    emb = {"model": config.MODELO_EMBED_INDICE, "passage": {"p1": vector(1), "p2": vector(1)}, "entity": {}, "fact": {}}
    meta = im.describir(corpus, emb, "abc")
    assert im.problemas(corpus, emb, "abc", meta, modelo=emb["model"], dimensiones=DIM) == []
    cambiado = {**corpus, "p1": {"title": "T", "text": "uno cambiado"}}
    assert any("cambiaron de texto" in p for p in im.problemas(cambiado, emb, "abc", meta, modelo=emb["model"], dimensiones=DIM))
    assert any("no es el archivo" in p for p in im.problemas(corpus, emb, "otro", meta, modelo=emb["model"], dimensiones=DIM))
    assert any("la consulta usa" in p for p in im.problemas(corpus, emb, "abc", meta, modelo="otro", dimensiones=DIM))
    assert any("dimensión" in p for p in im.problemas(corpus, emb, "abc", meta, modelo=emb["model"], dimensiones=DIM * 2))
    sin_p2 = {**emb, "passage": {"p1": vector(1)}}
    assert any("ids no coinciden" in p for p in im.problemas(corpus, sin_p2, "abc", None, modelo=emb["model"], dimensiones=DIM))
    with tempfile.TemporaryDirectory() as tmp:
        ruta = Path(tmp) / "embeddings.json"
        ruta.write_text(json.dumps(emb), encoding="utf-8")
        (Path(tmp) / im.META).write_text(json.dumps(im.describir(corpus, emb, im.sha256_archivo(ruta))), encoding="utf-8")
        im.comprobar(corpus, emb, ruta, modelo=emb["model"], dimensiones=DIM)
        try:
            im.comprobar(cambiado, emb, ruta)
            raise AssertionError("un pasaje con otro texto tiene que impedir la carga")
        except im.IndiceInvalido:
            pass


def probar_indice_actual() -> None:
    import responder_pluma as rp

    corpus = im.leer_corpus(ROOT / "extraido" / "corpus-grafo.jsonl")
    ruta = ROOT / "extraido" / "embeddings.json"
    emb = json.loads(ruta.read_text(encoding="utf-8"))
    dim = im.dimension(emb)
    im.comprobar(corpus, emb, ruta, modelo=str(emb.get("model") or ""), dimensiones=dim if dim is not None else -1)
    meta = json.loads((ROOT / "extraido" / im.META).read_text(encoding="utf-8"))
    manifiesto = json.loads((ROOT / "extraido" / "manifiesto-indice.json").read_text(encoding="utf-8"))
    oficial = next(a["sha256"] for a in manifiesto["archivos"] if a["ruta"] == "embeddings.json")
    assert meta["embeddings_sha256"] == oficial, "embeddings-meta.json describe otro archivo que el manifiesto"
    previo = rp._indice
    rp._indice = None
    try:
        base = rp.indice()
    finally:
        rp._indice = previo
    assert len(base["passage_ids"]) == 194 and base["pmatrix"].shape == (194, dim), base["pmatrix"].shape
    assert base.get("modelo_vectores") == emb.get("model")


def main() -> None:
    probar_reanudacion()
    probar_validacion()
    probar_indice_actual()
    print(f"índice: vectores atados a texto, modelo ({config.MODELO_EMBED_INDICE}) y dimensión ({DIM}); el actual carga")


if __name__ == "__main__":
    main()
